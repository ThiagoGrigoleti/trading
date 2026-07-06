import pandas as pd

from market_copilot.config.settings import RiskConfig, StrategyConfig
from market_copilot.core.enums import (
    DecisionStatus,
    MarketRegime,
    SessionBehavior,
    SetupType,
    SignalDirection,
)
from market_copilot.core.models import ChecklistResult, MarketContext, RiskPlan
from market_copilot.features.candles import (
    candle_from_mapping,
    is_strong_bear_candle,
    is_strong_bull_candle,
)
from market_copilot.features.levels import distance_to_nearest_level, session_levels
from market_copilot.features.market_structure import infer_market_regime
from market_copilot.strategy_doctrine.compliance import check_decision_compliance


class PriceActionChecklist:
    def __init__(self, risk: RiskConfig | RiskPlan, strategy: StrategyConfig) -> None:
        self.risk = risk
        self.strategy = strategy

    def evaluate(
        self, frame: pd.DataFrame, context: MarketContext | None = None
    ) -> ChecklistResult:
        if frame.empty:
            return self._wait(["No candles available"])
        if len(frame) < 8:
            return self._wait(["Need at least 8 candles before evaluating a setup"])

        visible = frame.copy()
        current = candle_from_mapping(visible.iloc[-1])
        prior = visible.iloc[:-1]
        regime = infer_market_regime(visible)
        levels = session_levels(prior)
        nearest_level_distance = distance_to_nearest_level(current.close, levels)

        score = 0
        reasons: list[str] = []
        direction = SignalDirection.NONE
        setup_type = SetupType.NONE

        if regime == MarketRegime.TREND_UP:
            score += 25
            reasons.append("Market regime favors long pullbacks or breakouts")
        elif regime == MarketRegime.TREND_DOWN:
            score += 25
            reasons.append("Market regime favors short pullbacks or breakouts")
        elif regime == MarketRegime.RANGE:
            reasons.append("Market appears to be inside a narrow range")
        elif regime == MarketRegime.VOLATILE:
            reasons.append("Market is volatile; demand extra clarity")
        else:
            reasons.append("Market regime is unclear")

        strong_bull = is_strong_bull_candle(current)
        strong_bear = is_strong_bear_candle(current)
        failed_breakout_direction = self._failed_breakout_direction(
            visible,
            strong_bull=strong_bull,
            strong_bear=strong_bear,
        )
        if strong_bull:
            score += 30
            reasons.append("Signal candle has a strong bullish body")
            if regime in {MarketRegime.TREND_UP, MarketRegime.UNKNOWN}:
                direction = SignalDirection.LONG
        elif strong_bear:
            score += 30
            reasons.append("Signal candle has a strong bearish body")
            if regime in {MarketRegime.TREND_DOWN, MarketRegime.UNKNOWN}:
                direction = SignalDirection.SHORT
        else:
            reasons.append("No clear signal candle")

        if failed_breakout_direction != SignalDirection.NONE:
            direction = failed_breakout_direction
            reasons.append("Failed breakout returned inside range with rejection")

        if (
            nearest_level_distance is not None
            and nearest_level_distance <= self.risk.min_stop_points
        ):
            score += 15
            reasons.append("Price is close to an important session level")
        else:
            reasons.append("Price is not close enough to an important level")

        middle_of_range = self._is_middle_of_range(visible)
        if middle_of_range and self.strategy.avoid_middle_of_range:
            reasons.append("Price is in the middle of the recent range")
        else:
            score += 10
            reasons.append("Price is not centered in the recent range")

        reward_risk = self._estimated_reward_risk(visible, direction)
        if reward_risk >= self.risk.min_reward_risk:
            score += 20
            reasons.append("Estimated room to target meets minimum reward/risk")
        else:
            reasons.append("Risk/reward below minimum")

        if direction != SignalDirection.NONE:
            setup_type = self._setup_type(visible, direction)
        doctrine_setup_type = self._native_doctrine_setup_type(
            visible=visible,
            direction=direction,
            legacy_setup_type=setup_type,
            regime=regime,
            context=context,
            strong_bull=strong_bull,
            strong_bear=strong_bear,
            middle_of_range=middle_of_range,
            reward_risk=reward_risk,
        )

        if context is not None:
            score = self._apply_context(context, score, direction, reasons)

        score = max(0, min(score, 100))
        if (
            score >= self.strategy.min_signal_score
            and direction != SignalDirection.NONE
            and reward_risk >= self.risk.min_reward_risk
            and not (middle_of_range and self.strategy.avoid_middle_of_range)
            and doctrine_setup_type != "NO_TRADE"
        ):
            return self._finalize_result(
                status=DecisionStatus.VALID,
                direction=direction,
                setup_type=setup_type,
                doctrine_setup_type=doctrine_setup_type,
                score=score,
                reasons=reasons,
            )

        return self._finalize_result(
            status=DecisionStatus.WAIT,
            direction=SignalDirection.NONE,
            setup_type=SetupType.NONE,
            doctrine_setup_type="NO_TRADE",
            score=score,
            reasons=reasons,
        )

    def _apply_context(
        self,
        context: MarketContext,
        score: int,
        direction: SignalDirection,
        reasons: list[str],
    ) -> int:
        """Nudge the score with session context. Never forces a trade; when in doubt, WAIT."""
        behavior = context.session_behavior
        if context.is_middle_of_range:
            score -= 10
            reasons.append("Market context: price sits in the middle of the day range")
        if self.strategy.penalize_chop and behavior == SessionBehavior.CHOP:
            score -= 15
            reasons.append("Market context: session is choppy; standing aside")
        if self.strategy.prefer_trend_alignment:
            up = {SessionBehavior.TREND_UP, SessionBehavior.STRONG_OPEN_UP}
            down = {SessionBehavior.TREND_DOWN, SessionBehavior.STRONG_OPEN_DOWN}
            if behavior in up:
                if direction == SignalDirection.LONG:
                    score += 5
                    reasons.append("Market context: aligned with an up session")
                elif direction == SignalDirection.SHORT:
                    score -= 10
                    reasons.append("Market context: short against an up session")
            elif behavior in down:
                if direction == SignalDirection.SHORT:
                    score += 5
                    reasons.append("Market context: aligned with a down session")
                elif direction == SignalDirection.LONG:
                    score -= 10
                    reasons.append("Market context: long against a down session")
        return score

    @staticmethod
    def _wait(reasons: list[str]) -> ChecklistResult:
        return PriceActionChecklist._finalize_result(
            status=DecisionStatus.WAIT,
            direction=SignalDirection.NONE,
            setup_type=SetupType.NONE,
            doctrine_setup_type="NO_TRADE",
            score=0,
            reasons=reasons,
        )

    @staticmethod
    def _is_middle_of_range(frame: pd.DataFrame) -> bool:
        recent = frame.tail(12)
        high = float(recent["high"].max())
        low = float(recent["low"].min())
        span = high - low
        if span <= 0:
            return True
        close = float(recent["close"].iloc[-1])
        middle = low + span / 2
        return abs(close - middle) <= span * 0.18

    def _estimated_reward_risk(self, frame: pd.DataFrame, direction: SignalDirection) -> float:
        if direction == SignalDirection.NONE:
            return 0.0

        current = candle_from_mapping(frame.iloc[-1])
        prior = frame.iloc[:-1]
        stop_points = max(abs(current.close - current.low), self.risk.min_stop_points)
        if direction == SignalDirection.SHORT:
            stop_points = max(abs(current.high - current.close), self.risk.min_stop_points)

        if stop_points > self.risk.max_stop_points:
            return 0.0

        prior_high = float(prior["high"].max())
        prior_low = float(prior["low"].min())
        if direction == SignalDirection.LONG:
            room = prior_high - current.close
            if current.close > prior_high:
                room = stop_points * self.risk.min_reward_risk
        else:
            room = current.close - prior_low
            if current.close < prior_low:
                room = stop_points * self.risk.min_reward_risk
        return max(room, 0.0) / stop_points

    @classmethod
    def _setup_type(cls, frame: pd.DataFrame, direction: SignalDirection) -> SetupType:
        if cls._failed_breakout_direction(frame) == direction:
            return SetupType.FAILED_BREAKOUT
        current_close = float(frame["close"].iloc[-1])
        prior = frame.iloc[:-1]
        if direction == SignalDirection.LONG and current_close > float(prior["high"].max()):
            return SetupType.BREAKOUT
        if direction == SignalDirection.SHORT and current_close < float(prior["low"].min()):
            return SetupType.BREAKOUT
        return SetupType.PULLBACK

    @staticmethod
    def _failed_breakout_direction(
        frame: pd.DataFrame,
        *,
        strong_bull: bool | None = None,
        strong_bear: bool | None = None,
    ) -> SignalDirection:
        if len(frame) < 2:
            return SignalDirection.NONE
        current = candle_from_mapping(frame.iloc[-1])
        prior = frame.iloc[:-1]
        prior_high = float(prior["high"].max())
        prior_low = float(prior["low"].min())
        strong_bull = is_strong_bull_candle(current) if strong_bull is None else strong_bull
        strong_bear = is_strong_bear_candle(current) if strong_bear is None else strong_bear
        if current.high > prior_high and current.close < prior_high and strong_bear:
            return SignalDirection.SHORT
        if current.low < prior_low and current.close > prior_low and strong_bull:
            return SignalDirection.LONG
        return SignalDirection.NONE

    @staticmethod
    def _native_doctrine_setup_type(
        *,
        visible: pd.DataFrame,
        direction: SignalDirection,
        legacy_setup_type: SetupType,
        regime: MarketRegime,
        context: MarketContext | None,
        strong_bull: bool,
        strong_bear: bool,
        middle_of_range: bool,
        reward_risk: float,
    ) -> str:
        if direction == SignalDirection.NONE:
            return "NO_TRADE"
        if middle_of_range:
            return "NO_TRADE"
        if reward_risk <= 0:
            return "NO_TRADE"
        if context is not None and context.session_behavior == SessionBehavior.CHOP:
            return "NO_TRADE"
        if legacy_setup_type == SetupType.FAILED_BREAKOUT:
            return "FAILED_BREAKOUT"
        if PriceActionChecklist._is_climax_reversal(direction, context, strong_bull, strong_bear):
            return "REVERSAL_AFTER_CLIMAX"
        if PriceActionChecklist._is_range_extreme_scalp(
            direction, context, strong_bull, strong_bear
        ):
            return "RANGE_EXTREME_SCALP"
        if legacy_setup_type == SetupType.BREAKOUT:
            return "BREAKOUT_WITH_FOLLOW_THROUGH"
        if PriceActionChecklist._is_breakout_pullback(visible, direction, strong_bull, strong_bear):
            return "BREAKOUT_PULLBACK"
        if PriceActionChecklist._is_trend_pullback(
            visible,
            direction=direction,
            regime=regime,
            context=context,
            strong_bull=strong_bull,
            strong_bear=strong_bear,
        ):
            return "TREND_PULLBACK"
        return "NO_TRADE"

    @staticmethod
    def _is_trend_pullback(
        frame: pd.DataFrame,
        *,
        direction: SignalDirection,
        regime: MarketRegime,
        context: MarketContext | None,
        strong_bull: bool,
        strong_bear: bool,
    ) -> bool:
        if direction == SignalDirection.LONG:
            trend_ok = regime == MarketRegime.TREND_UP or (
                context is not None
                and context.session_behavior
                in {SessionBehavior.TREND_UP, SessionBehavior.STRONG_OPEN_UP}
            )
            return trend_ok and strong_bull and PriceActionChecklist._had_pullback(frame, True)
        if direction == SignalDirection.SHORT:
            trend_ok = regime == MarketRegime.TREND_DOWN or (
                context is not None
                and context.session_behavior
                in {SessionBehavior.TREND_DOWN, SessionBehavior.STRONG_OPEN_DOWN}
            )
            return trend_ok and strong_bear and PriceActionChecklist._had_pullback(frame, False)
        return False

    @staticmethod
    def _had_pullback(frame: pd.DataFrame, bullish_trend: bool) -> bool:
        closes = frame.iloc[:-1].tail(5)["close"].astype(float)
        if len(closes) < 3:
            return False
        changes = closes.diff().dropna()
        return bool((changes < 0).any()) if bullish_trend else bool((changes > 0).any())

    @staticmethod
    def _is_breakout_pullback(
        frame: pd.DataFrame,
        direction: SignalDirection,
        strong_bull: bool,
        strong_bear: bool,
    ) -> bool:
        if len(frame) < 5:
            return False
        current = candle_from_mapping(frame.iloc[-1])
        before_recent = frame.iloc[:-4]
        recent = frame.iloc[-4:-1]
        if before_recent.empty:
            return False
        previous_high = float(before_recent["high"].max())
        previous_low = float(before_recent["low"].min())
        if direction == SignalDirection.LONG:
            had_breakout = float(recent["close"].max()) > previous_high
            held_breakout = current.low >= previous_high - 1e-9
            return had_breakout and held_breakout and strong_bull
        if direction == SignalDirection.SHORT:
            had_breakout = float(recent["close"].min()) < previous_low
            held_breakout = current.high <= previous_low + 1e-9
            return had_breakout and held_breakout and strong_bear
        return False

    @staticmethod
    def _is_climax_reversal(
        direction: SignalDirection,
        context: MarketContext | None,
        strong_bull: bool,
        strong_bear: bool,
    ) -> bool:
        if context is None:
            return False
        if context.session_behavior == SessionBehavior.CLIMAX_UP:
            return direction == SignalDirection.SHORT and strong_bear
        if context.session_behavior == SessionBehavior.CLIMAX_DOWN:
            return direction == SignalDirection.LONG and strong_bull
        return False

    @staticmethod
    def _is_range_extreme_scalp(
        direction: SignalDirection,
        context: MarketContext | None,
        strong_bull: bool,
        strong_bear: bool,
    ) -> bool:
        if context is None or context.session_behavior != SessionBehavior.RANGE:
            return False
        if context.is_middle_of_range or context.range_position is None:
            return False
        if direction == SignalDirection.LONG:
            return context.range_position <= 0.20 and strong_bull
        if direction == SignalDirection.SHORT:
            return context.range_position >= 0.80 and strong_bear
        return False

    @staticmethod
    def _finalize_result(
        *,
        status: DecisionStatus,
        direction: SignalDirection,
        setup_type: SetupType,
        doctrine_setup_type: str,
        score: int,
        reasons: list[str],
    ) -> ChecklistResult:
        compliance = check_decision_compliance(
            {
                "status": status.value,
                "setup_type": doctrine_setup_type,
                "reasons": reasons,
            }
        )
        final_status = status
        final_direction = direction
        final_setup_type = setup_type
        final_reasons = list(reasons)
        if status == DecisionStatus.VALID and not compliance.compliant:
            final_status = DecisionStatus.WAIT
            final_direction = SignalDirection.NONE
            final_setup_type = SetupType.NONE
            final_reasons.append("Doctrine compliance blocked a VALID decision")
        return ChecklistResult(
            status=final_status,
            direction=final_direction,
            setup_type=final_setup_type,
            doctrine_setup_type=doctrine_setup_type,
            doctrine_compliance=compliance.compliant,
            doctrine_violations=compliance.violations,
            forbidden_terms_found=compliance.forbidden_terms_found,
            score=score,
            reasons=final_reasons,
        )

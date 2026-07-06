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

        if context is not None:
            score = self._apply_context(context, score, direction, reasons)

        score = max(0, min(score, 100))
        if (
            score >= self.strategy.min_signal_score
            and direction != SignalDirection.NONE
            and reward_risk >= self.risk.min_reward_risk
            and not (middle_of_range and self.strategy.avoid_middle_of_range)
        ):
            return ChecklistResult(
                status=DecisionStatus.VALID,
                direction=direction,
                setup_type=setup_type,
                score=score,
                reasons=reasons,
            )

        return ChecklistResult(
            status=DecisionStatus.WAIT,
            direction=SignalDirection.NONE,
            setup_type=SetupType.NONE,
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
        return ChecklistResult(
            status=DecisionStatus.WAIT,
            direction=SignalDirection.NONE,
            setup_type=SetupType.NONE,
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

    @staticmethod
    def _setup_type(frame: pd.DataFrame, direction: SignalDirection) -> SetupType:
        current_close = float(frame["close"].iloc[-1])
        prior = frame.iloc[:-1]
        if direction == SignalDirection.LONG and current_close > float(prior["high"].max()):
            return SetupType.BREAKOUT
        if direction == SignalDirection.SHORT and current_close < float(prior["low"].min()):
            return SetupType.BREAKOUT
        return SetupType.PULLBACK

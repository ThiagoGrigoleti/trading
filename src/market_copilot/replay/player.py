from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from market_copilot.config.settings import AppConfig
from market_copilot.core.enums import MarketRegime, SignalDirection
from market_copilot.core.models import ChecklistResult, MarketContext
from market_copilot.data.csv_loader import load_ohlcv_csv
from market_copilot.data.quality.context import prepare_data_quality_context
from market_copilot.data.sessions import _coerce_date, add_session_date, get_available_sessions
from market_copilot.features.context_builder import MarketContextBuilder, market_context_fields
from market_copilot.features.levels import session_levels
from market_copilot.features.market_structure import infer_market_regime
from market_copilot.reports.html_report import write_html_report
from market_copilot.reports.session_report import summarize_decisions, write_summary_json
from market_copilot.reports.trade_journal import (
    write_decisions_csv,
    write_decisions_jsonl,
    write_trades_csv,
)
from market_copilot.risk.manager import RiskManager
from market_copilot.strategies.price_action_checklist import PriceActionChecklist
from market_copilot.strategy_doctrine.compliance import check_decision_compliance


@dataclass(frozen=True)
class ReplayRunResult:
    run_dir: Path
    decisions: list[dict[str, Any]]
    summary: dict[str, Any]


class ReplaySessionNotFoundError(ValueError):
    """Raised when a ``--date`` filter does not match any available session."""

    def __init__(self, session_date: str, available: list[str]) -> None:
        self.session_date = session_date
        self.available = available
        listed = ", ".join(available) if available else "none"
        super().__init__(
            f"No session found for date '{session_date}'. Available dates: {listed}"
        )


def run_replay(
    config: AppConfig,
    *,
    output_root: Path | str = Path("reports/runs"),
    max_candles: int | None = None,
    data_quality: dict[str, Any] | None = None,
    session_date: str | None = None,
) -> ReplayRunResult:
    if data_quality is None:
        data_quality = prepare_data_quality_context(config).summary
    frame = load_ohlcv_csv(config.backtest.data_path)
    if max_candles is not None:
        frame = frame.head(max_candles)

    timezone = config.market.timezone
    frame = add_session_date(frame, timezone)
    target_date = None
    if session_date is not None:
        available = get_available_sessions(frame, timezone)
        if session_date not in available:
            raise ReplaySessionNotFoundError(session_date, available)
        target_date = _coerce_date(session_date)

    checklist = PriceActionChecklist(config.risk, config.strategy)
    risk_manager = RiskManager(config.to_risk_plan())
    builder = MarketContextBuilder(config)
    decisions: list[dict[str, Any]] = []

    for index in range(len(frame)):
        visible = frame.iloc[: index + 1]
        current = visible.iloc[-1]
        current_date = current["session_date"]
        if target_date is not None and current_date != target_date:
            continue
        session_visible = visible.loc[visible["session_date"] == current_date]
        context = builder.build_context(
            visible,
            session_visible,
            config.market.symbol,
            config.market.timeframe,
            current["timestamp"],
            config,
        )
        result = checklist.evaluate(visible, context=context)
        decisions.append(
            _decision_record(config, visible, index, result, risk_manager, context)
        )

    run_dir = create_run_dir(Path(output_root), prefix="replay")
    summary = summarize_decisions(
        decisions,
        trades=[],
        symbol=config.market.symbol,
        timeframe=config.market.timeframe,
        total_candles=len(decisions),
        data_quality=data_quality,
        dataset_id=_dataset_id(data_quality),
    )
    write_decisions_jsonl(decisions, run_dir / "decisions.jsonl")
    write_decisions_csv(decisions, run_dir / "decisions.csv")
    write_trades_csv([], run_dir / "trades.csv")
    write_summary_json(summary, run_dir / "summary.json")
    write_html_report(run_dir, summary, decisions, trades=[])
    return ReplayRunResult(run_dir=run_dir, decisions=decisions, summary=summary)


def _dataset_id(data_quality: dict[str, Any]) -> str | None:
    value = data_quality.get("dataset_id")
    return str(value) if value else None


def _decision_record(
    config: AppConfig,
    visible: pd.DataFrame,
    index: int,
    result: ChecklistResult,
    risk_manager: RiskManager,
    context: MarketContext | None = None,
) -> dict[str, Any]:
    current = visible.iloc[-1]
    prior = visible.iloc[:-1]
    regime = infer_market_regime(visible)
    levels = session_levels(prior)
    lock_reason = risk_manager.lock_reason()
    record: dict[str, Any] = {
        "timestamp": _format_timestamp(current["timestamp"]),
        "symbol": config.market.symbol,
        "timeframe": config.market.timeframe,
        "candle": {
            "open": float(current["open"]),
            "high": float(current["high"]),
            "low": float(current["low"]),
            "close": float(current["close"]),
            "volume": float(current["volume"]),
        },
        "market_regime": regime.value,
        "preferred_direction": _preferred_direction(regime).value,
        "status": result.status.value,
        "direction": result.direction.value,
        "setup_type": result.setup_type.value,
        "score": result.score,
        "reasons": result.reasons,
        "detected_levels": [float(level) for level in levels],
        "risk_flags": [lock_reason] if lock_reason else [],
        "trade_allowed": risk_manager.can_trade(),
        "candle_number": index + 1,
        "candles_available": len(visible),
    }
    if context is not None:
        record.update(market_context_fields(context))
    record["doctrine_setup_type"] = result.doctrine_setup_type or _doctrine_setup_type(
        record["setup_type"]
    )
    compliance_payload = dict(record)
    compliance_payload["setup_type"] = record["doctrine_setup_type"]
    compliance = check_decision_compliance(compliance_payload)
    doctrine_compliance = (
        result.doctrine_compliance
        if result.doctrine_compliance is not None
        else compliance.compliant
    )
    doctrine_violations = result.doctrine_violations or compliance.violations
    forbidden_terms_found = result.forbidden_terms_found or compliance.forbidden_terms_found
    record.update(
        {
            "doctrine_compliance": doctrine_compliance,
            "doctrine_violations": doctrine_violations,
            "forbidden_terms_found": forbidden_terms_found,
        }
    )
    return record


def _doctrine_setup_type(setup_type: object) -> str:
    legacy = str(setup_type)
    if legacy == "NONE":
        return "NO_TRADE"
    if legacy == "PULLBACK":
        return "TREND_PULLBACK"
    if legacy == "BREAKOUT":
        return "BREAKOUT_WITH_FOLLOW_THROUGH"
    if legacy == "REVERSAL":
        return "REVERSAL_AFTER_CLIMAX"
    return legacy


def _preferred_direction(regime: MarketRegime) -> SignalDirection:
    if regime == MarketRegime.TREND_UP:
        return SignalDirection.LONG
    if regime == MarketRegime.TREND_DOWN:
        return SignalDirection.SHORT
    return SignalDirection.NONE


def _format_timestamp(value: object) -> str:
    return str(pd.Timestamp(value).strftime("%Y-%m-%d %H:%M"))


def create_run_dir(output_root: Path, *, prefix: str) -> Path:
    output_root.mkdir(parents=True, exist_ok=True)
    base_id = f"{prefix}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    candidate = output_root / base_id
    suffix = 1
    while candidate.exists():
        candidate = output_root / f"{base_id}-{suffix}"
        suffix += 1
    candidate.mkdir(parents=True)
    return candidate

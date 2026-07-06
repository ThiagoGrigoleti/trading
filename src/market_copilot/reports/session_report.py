from __future__ import annotations

import json
from collections import Counter
from itertools import accumulate
from pathlib import Path
from typing import Any, cast


def summarize_decisions(
    decisions: list[dict[str, Any]],
    *,
    trades: list[dict[str, Any]] | None = None,
    symbol: str | None = None,
    timeframe: str | None = None,
    total_candles: int | None = None,
    data_quality: dict[str, Any] | None = None,
    dataset_id: str | None = None,
) -> dict[str, Any]:
    trade_rows = trades or []
    valid_decisions = [row for row in decisions if row.get("status") == "VALID"]
    scores = [float(row.get("score", 0)) for row in decisions]
    summary: dict[str, Any] = {
        "symbol": symbol or _first_string(decisions, "symbol"),
        "timeframe": timeframe or _first_string(decisions, "timeframe"),
        "total_candles": total_candles if total_candles is not None else len(decisions),
        "total_decisions": len(decisions),
        "total_valid": sum(1 for row in decisions if row.get("status") == "VALID"),
        "total_wait": sum(1 for row in decisions if row.get("status") == "WAIT"),
        "total_invalid": sum(1 for row in decisions if row.get("status") == "INVALID"),
        "valid_long": sum(1 for row in valid_decisions if row.get("direction") == "LONG"),
        "valid_short": sum(1 for row in valid_decisions if row.get("direction") == "SHORT"),
        "most_common_reasons": _most_common_reasons(decisions),
        "average_score": round(sum(scores) / len(scores), 2) if scores else 0.0,
        "trades_count": len(trade_rows),
    }
    if dataset_id:
        summary["dataset_id"] = dataset_id
    if data_quality is not None:
        summary["data_quality"] = data_quality
    summary.update(_trade_metrics(trade_rows))
    doctrine_rows = decisions if decisions else trade_rows
    summary.update(_doctrine_metrics(doctrine_rows))
    summary.update(_context_distributions(decisions))
    summary.update(_market_context_block(decisions))
    return summary


_PROXIMITY_FIELDS = {
    "near_vwap_count": "is_near_vwap",
    "near_day_high_count": "is_near_day_high",
    "near_day_low_count": "is_near_day_low",
    "near_previous_day_high_count": "is_near_previous_day_high",
    "near_previous_day_low_count": "is_near_previous_day_low",
    "middle_of_range_count": "is_middle_of_range",
}

_FINAL_LEVEL_KEYS = [
    "previous_day_high",
    "previous_day_low",
    "previous_day_close",
    "current_day_open",
    "current_day_high_so_far",
    "current_day_low_so_far",
    "initial_balance_high",
    "initial_balance_low",
    "vwap",
]


def _market_context_block(decisions: list[dict[str, Any]]) -> dict[str, Any]:
    """Nested, human-oriented view of the session context for reports/summary.

    Returns ``{}`` when no decision carries session context so the block only
    appears for context-aware replay runs (backtests stay unchanged).
    """
    if not any("session_phase" in row for row in decisions):
        return {}
    phase_counter: Counter[str] = Counter()
    behavior_counter: Counter[str] = Counter()
    for row in decisions:
        phase = row.get("session_phase")
        behavior = row.get("session_behavior")
        if phase is not None:
            phase_counter[str(phase)] += 1
        if behavior is not None:
            behavior_counter[str(behavior)] += 1
    block: dict[str, Any] = {
        "dominant_session_behavior": _dominant_behavior(behavior_counter),
        "phase_distribution": dict(phase_counter),
        "behavior_distribution": dict(behavior_counter),
        "final_levels": _final_levels(decisions),
    }
    for count_key, field in _PROXIMITY_FIELDS.items():
        block[count_key] = sum(1 for row in decisions if bool(row.get(field)))
    return {"market_context": block}


def _final_levels(decisions: list[dict[str, Any]]) -> dict[str, Any]:
    latest = next(
        (row for row in reversed(decisions) if "current_day_high_so_far" in row), None
    )
    if latest is None:
        return {key: None for key in _FINAL_LEVEL_KEYS}
    return {key: latest.get(key) for key in _FINAL_LEVEL_KEYS}


def _context_distributions(decisions: list[dict[str, Any]]) -> dict[str, Any]:
    if not any("session_phase" in row for row in decisions):
        return {}
    phase_counter: Counter[str] = Counter()
    behavior_counter: Counter[str] = Counter()
    valid_by_phase: Counter[str] = Counter()
    valid_by_behavior: Counter[str] = Counter()
    for row in decisions:
        phase = row.get("session_phase")
        behavior = row.get("session_behavior")
        if phase is not None:
            phase_counter[str(phase)] += 1
        if behavior is not None:
            behavior_counter[str(behavior)] += 1
        if row.get("status") == "VALID":
            if phase is not None:
                valid_by_phase[str(phase)] += 1
            if behavior is not None:
                valid_by_behavior[str(behavior)] += 1
    return {
        "session_phase_distribution": dict(phase_counter),
        "session_behavior_distribution": dict(behavior_counter),
        "signals_by_session_phase": dict(valid_by_phase),
        "signals_by_session_behavior": dict(valid_by_behavior),
        "dominant_session_behavior": _dominant_behavior(behavior_counter),
    }


def _doctrine_metrics(decisions: list[dict[str, Any]]) -> dict[str, Any]:
    if not any("doctrine_compliance" in row for row in decisions):
        return {}
    setup_counter: Counter[str] = Counter()
    forbidden_terms_count = 0
    for row in decisions:
        doctrine_setup = row.get("doctrine_setup_type")
        if doctrine_setup is not None:
            setup_counter[str(doctrine_setup)] += 1
        forbidden_terms = row.get("forbidden_terms_found", [])
        if isinstance(forbidden_terms, list):
            forbidden_terms_count += len(forbidden_terms)
    total = len(decisions)
    if total == 0:
        return {
            "doctrine_setup_distribution": {},
            "doctrine_compliance_rate": 0.0,
            "invalid_setup_rate": 0.0,
            "forbidden_terms_count": 0,
        }
    compliant = sum(1 for row in decisions if bool(row.get("doctrine_compliance")))
    invalid_setup = sum(
        1
        for row in decisions
        if "setup type is outside the doctrine" in row.get("doctrine_violations", [])
    )
    return {
        "doctrine_setup_distribution": dict(setup_counter),
        "doctrine_compliance_rate": round((compliant / total) * 100, 2),
        "invalid_setup_rate": round((invalid_setup / total) * 100, 2),
        "forbidden_terms_count": forbidden_terms_count,
    }


def _dominant_behavior(counter: Counter[str]) -> str | None:
    for behavior, _ in counter.most_common():
        if behavior != "UNKNOWN":
            return behavior
    return None


def write_summary_json(summary: MappingLike, path: Path | str) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(dict(summary), indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    return output_path


def load_summary(path: Path | str) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(Path(path).read_text(encoding="utf-8")))


def _first_string(rows: list[dict[str, Any]], key: str) -> str | None:
    for row in rows:
        value = row.get(key)
        if isinstance(value, str):
            return value
    return None


def _most_common_reasons(decisions: list[dict[str, Any]], limit: int = 10) -> list[dict[str, Any]]:
    counter: Counter[str] = Counter()
    for row in decisions:
        reasons = row.get("reasons", [])
        if isinstance(reasons, list):
            counter.update(str(reason) for reason in reasons)
    return [
        {"reason": reason, "count": count}
        for reason, count in counter.most_common(limit)
    ]


def _trade_metrics(trades: list[dict[str, Any]]) -> dict[str, float | None]:
    if not trades:
        return {
            "win_rate": None,
            "net_result": None,
            "max_drawdown": None,
        }
    pnls = [float(trade.get("pnl", 0.0)) for trade in trades]
    wins = [pnl for pnl in pnls if pnl > 0]
    return {
        "win_rate": round((len(wins) / len(pnls)) * 100, 2),
        "net_result": round(sum(pnls), 2),
        "max_drawdown": round(_max_drawdown(pnls), 2),
    }


def _max_drawdown(pnls: list[float]) -> float:
    peak = 0.0
    drawdown = 0.0
    for equity in accumulate(pnls):
        peak = max(peak, equity)
        drawdown = min(drawdown, equity - peak)
    return drawdown


MappingLike = dict[str, Any]

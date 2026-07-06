from __future__ import annotations

import csv
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def format_trade_journal_rows(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "entry_time": trade.get("entry_time"),
            "exit_time": trade.get("exit_time"),
            "direction": trade.get("direction"),
            "setup_type": trade.get("setup_type"),
            "contracts": trade.get("contracts"),
            "pnl": trade.get("pnl"),
        }
        for trade in trades
    ]


def write_decisions_jsonl(
    decisions: Sequence[Mapping[str, Any]], path: Path | str
) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for decision in decisions:
            handle.write(json.dumps(dict(decision), ensure_ascii=False, default=str))
            handle.write("\n")
    return output_path


def write_decisions_csv(decisions: Sequence[Mapping[str, Any]], path: Path | str) -> Path:
    return _write_mapping_csv(decisions, Path(path))


def write_trades_csv(trades: Sequence[Mapping[str, Any]], path: Path | str) -> Path | None:
    if not trades:
        return None
    return _write_mapping_csv(trades, Path(path))


def load_decisions_jsonl(path: Path | str) -> list[dict[str, Any]]:
    input_path = Path(path)
    if not input_path.exists():
        return []
    return [
        json.loads(line)
        for line in input_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def load_trades_csv(path: Path | str) -> list[dict[str, Any]]:
    input_path = Path(path)
    if not input_path.exists():
        return []
    with input_path.open("r", encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _write_mapping_csv(rows: Sequence[Mapping[str, Any]], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = _fieldnames(rows)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _csv_value(row.get(key)) for key in fieldnames})
    return path


def _fieldnames(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    preferred = [
        "timestamp",
        "symbol",
        "timeframe",
        "candle_number",
        "candles_available",
        "market_regime",
        "preferred_direction",
        "status",
        "direction",
        "setup_type",
        "score",
        "trade_allowed",
    ]
    discovered: list[str] = []
    for row in rows:
        for key in row:
            if key not in discovered:
                discovered.append(key)
    ordered = [key for key in preferred if key in discovered]
    ordered.extend(key for key in discovered if key not in ordered)
    return ordered


def _csv_value(value: Any) -> Any:
    if isinstance(value, (list, dict, tuple)):
        return json.dumps(value, ensure_ascii=False, default=str)
    return value

from __future__ import annotations

import fnmatch
import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from market_copilot.data.external.dataset_profiles import (
    ExternalDatasetProfile,
    get_dataset_profile,
)
from market_copilot.data.importers.base import importer_from_name, read_flexible_csv
from market_copilot.data.quality.checks import audit_ohlcv
from market_copilot.data.quality.gate import DataQualityGate, QualityGateResult
from market_copilot.data.quality.report import DataQualityReport
from market_copilot.data.storage.catalog import DatasetCatalog
from market_copilot.data.storage.writer import write_dataset


@dataclass(frozen=True)
class LocalExternalImportResult:
    profile: ExternalDatasetProfile
    input_path: Path
    selected_csv: Path
    output_path: Path
    quality_report: DataQualityReport
    gate_result: QualityGateResult
    metadata: dict[str, Any]
    catalog_entry: dict[str, Any]
    csv_candidates: list[Path]
    config_path: Path | None = None


def import_local_external_dataset(
    *,
    profile_id: str,
    input_path: Path | str,
    output_path: Path | str,
    symbol: str,
    timeframe: str,
    timezone: str,
    csv_format: str = "auto",
    file_pattern: str | None = None,
    session_start: str = "09:00",
    session_end: str = "18:00",
    write_config: Path | str | None = None,
    catalog: DatasetCatalog | None = None,
) -> LocalExternalImportResult:
    profile = get_dataset_profile(profile_id)
    source_path = Path(input_path)
    output = Path(output_path)
    candidates = inspect_external_path(source_path, file_pattern=file_pattern)
    selected = _select_csv(candidates, file_pattern=file_pattern)
    frame = _import_csv(selected, csv_format=csv_format, timezone=timezone)
    quality = audit_ohlcv(
        frame,
        expected_timeframe=timeframe,
        session_start=session_start,
        session_end=session_end,
        timezone=timezone,
    )
    gate_result = DataQualityGate().evaluate(quality)
    metadata = write_dataset(
        frame,
        output,
        symbol=symbol,
        timeframe=timeframe,
        source=profile.id,
        timezone=timezone,
        quality_report=quality,
        command_used=f"external import-local --profile {profile.id} --input {source_path}",
        extra={
            "external_profile": profile.id,
            "provider": profile.provider,
            "selected_csv": str(selected),
            "input_path": str(source_path),
            "gate_status": gate_result.status.value,
            "session_start": session_start,
            "session_end": session_end,
        },
    )
    catalog_entry = (catalog or DatasetCatalog()).register_dataset(metadata)
    config_path = None
    if write_config is not None:
        config_path = write_external_config(
            Path(write_config),
            data_path=output,
            symbol=symbol,
            timeframe=timeframe,
            timezone=timezone,
            session_start=session_start,
            session_end=session_end,
        )
    return LocalExternalImportResult(
        profile=profile,
        input_path=source_path,
        selected_csv=selected,
        output_path=output,
        quality_report=quality,
        gate_result=gate_result,
        metadata=metadata.to_dict(),
        catalog_entry=catalog_entry,
        csv_candidates=candidates,
        config_path=config_path,
    )


def inspect_external_path(path: Path | str, *, file_pattern: str | None = None) -> list[Path]:
    source_path = Path(path)
    if source_path.is_dir():
        candidates = sorted(source_path.rglob("*.csv"))
    elif source_path.suffix.lower() == ".zip":
        extract_dir = source_path.parent / f"{source_path.stem}_extracted"
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(source_path) as handle:
            handle.extractall(extract_dir)
        candidates = sorted(extract_dir.rglob("*.csv"))
    elif source_path.suffix.lower() == ".csv":
        candidates = [source_path]
    else:
        raise ValueError(
            f"Unsupported external input. Use .zip, .csv or a directory: {source_path}"
        )

    if file_pattern:
        candidates = [
            path
            for path in candidates
            if fnmatch.fnmatch(path.name, file_pattern) or fnmatch.fnmatch(str(path), file_pattern)
        ]
    return candidates


def write_external_config(
    path: Path,
    *,
    data_path: Path,
    symbol: str,
    timeframe: str,
    timezone: str,
    session_start: str = "09:00",
    session_end: str = "18:00",
) -> Path:
    symbol_upper = symbol.upper()
    is_win = symbol_upper.startswith("WIN") or symbol_upper.startswith("IND")
    payload: dict[str, Any] = {
        "market": {
            "symbol": symbol,
            "timeframe": timeframe,
            "session_start": session_start,
            "session_end": session_end,
            "timezone": timezone,
            "point_value": 0.20 if is_win else 1.0,
            "tick_size": 5 if is_win else 0.0001,
            "initial_balance_minutes": 60,
            "level_near_threshold_points": 100 if is_win else 0.01,
        },
        "session": {
            "opening_minutes": 60,
            "morning_end": "12:00",
            "midday_end": "14:00",
            "afternoon_end": "17:00",
            "closing_minutes": 60,
        },
        "risk": {
            "initial_capital": 100000,
            "max_risk_per_trade_pct": 0.25,
            "max_daily_loss_pct": 1.0,
            "max_trades_per_day": 3,
            "min_stop_points": 100 if is_win else 0.001,
            "max_stop_points": 600 if is_win else 0.01,
            "min_reward_risk": 1.5,
            "min_contracts": 1,
            "max_contracts": 5,
        },
        "strategy": {
            "name": "price_action_checklist",
            "min_signal_score": 70,
            "avoid_middle_of_range": True,
            "use_vwap": True,
            "use_previous_day_levels": True,
            "penalize_chop": True,
            "prefer_trend_alignment": True,
        },
        "backtest": {
            "data_path": str(data_path),
            "commission_per_contract": 0.25 if is_win else 0,
            "slippage_points": 5 if is_win else 0,
        },
        "data_quality": {
            "min_score_ok": 90,
            "min_score_warn": 70,
            "block_on_errors": True,
            "block_on_invalid_ohlc": True,
            "block_on_duplicate_timestamps": True,
            "block_on_missing_required_columns": True,
            "allow_low_quality_default": False,
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    return path


def describe_csv(path: Path) -> dict[str, Any]:
    try:
        raw = read_flexible_csv(path)
    except Exception as exc:
        return {"path": str(path), "error": str(exc)}
    return {
        "path": str(path),
        "columns": [str(column) for column in raw.columns],
        "rows_sampled": len(raw),
    }


def _select_csv(candidates: list[Path], *, file_pattern: str | None) -> Path:
    if not candidates:
        raise ValueError("No CSV files found in external input.")
    if len(candidates) > 1 and file_pattern is None:
        names = ", ".join(str(path) for path in candidates)
        raise ValueError(f"Multiple CSV files found. Use --file-pattern. Candidates: {names}")
    return candidates[0]


def _import_csv(path: Path, *, csv_format: str, timezone: str) -> pd.DataFrame:
    formats = ["generic", "profit", "tradingview", "mt5"] if csv_format == "auto" else [csv_format]
    errors: list[str] = []
    for candidate_format in formats:
        try:
            return importer_from_name(candidate_format).import_csv(path, timezone=timezone)
        except Exception as exc:
            errors.append(f"{candidate_format}: {exc}")

    columns = _columns_or_unknown(path)
    raise ValueError(
        "Could not detect external CSV format. Columns found: "
        f"{columns}. Try --format generic/profit/tradingview/mt5. Errors: {'; '.join(errors)}"
    )


def _columns_or_unknown(path: Path) -> str:
    try:
        raw = read_flexible_csv(path)
    except Exception:
        return "unknown"
    return json.dumps([str(column) for column in raw.columns])

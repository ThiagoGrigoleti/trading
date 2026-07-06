from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from market_copilot.config.settings import AppConfig
from market_copilot.data.importers.base import INTERNAL_COLUMNS, to_float_series
from market_copilot.data.quality.checks import audit_ohlcv
from market_copilot.data.quality.gate import (
    DataQualityGate,
    DataQualityGatePolicy,
    QualityGateResult,
    QualityGateStatus,
)
from market_copilot.data.quality.report import DataQualityReport


class DataQualityGateError(RuntimeError):
    def __init__(self, message: str, result: QualityGateResult) -> None:
        super().__init__(message)
        self.result = result


@dataclass(frozen=True)
class DataQualityRunContext:
    report: DataQualityReport
    gate_result: QualityGateResult
    summary: dict[str, Any]
    override_used: bool


def prepare_data_quality_context(
    config: AppConfig,
    *,
    dataset_entry: dict[str, Any] | None = None,
    allow_low_quality: bool = False,
    force: bool = False,
) -> DataQualityRunContext:
    frame = read_ohlcv_for_audit(config.backtest.data_path)
    report = audit_ohlcv(
        frame,
        expected_timeframe=config.market.timeframe,
        session_start=config.market.session_start,
        session_end=config.market.session_end,
        timezone=config.market.timezone,
    )
    gate_result = DataQualityGate(_policy_from_config(config)).evaluate(report)
    effective_allow = allow_low_quality or config.data_quality.allow_low_quality_default
    override_used = _enforce_gate(
        gate_result,
        data_path=config.backtest.data_path,
        allow_low_quality=effective_allow,
        force=force,
    )
    metadata = _metadata_for_dataset(config.backtest.data_path, dataset_entry)
    summary = data_quality_summary(
        report,
        gate_result,
        metadata=metadata,
        override_used=override_used,
    )
    return DataQualityRunContext(
        report=report,
        gate_result=gate_result,
        summary=summary,
        override_used=override_used,
    )


def read_ohlcv_for_audit(path: Path | str) -> pd.DataFrame:
    frame = pd.read_csv(path)
    if "timestamp" in frame:
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    for column in INTERNAL_COLUMNS:
        if column != "timestamp" and column in frame:
            frame[column] = to_float_series(frame[column])
    return frame


def data_quality_summary(
    report: DataQualityReport,
    gate_result: QualityGateResult,
    *,
    metadata: dict[str, Any] | None = None,
    override_used: bool,
) -> dict[str, Any]:
    metadata = metadata or {}
    summary: dict[str, Any] = {
        "quality_score": report.quality_score,
        "gate_status": gate_result.status.value,
        "gate_reasons": list(gate_result.reasons),
        "warnings": list(gate_result.warnings),
        "errors": list(gate_result.errors),
        "override_used": override_used,
    }
    for summary_key, metadata_key in [
        ("dataset_id", "id"),
        ("dataset_metadata_path", "metadata_path"),
        ("dataset_sha256", "sha256"),
    ]:
        value = metadata.get(metadata_key)
        if value:
            summary[summary_key] = value
    return summary


def _policy_from_config(config: AppConfig) -> DataQualityGatePolicy:
    return DataQualityGatePolicy(
        min_score_ok=config.data_quality.min_score_ok,
        min_score_warn=config.data_quality.min_score_warn,
        block_on_errors=config.data_quality.block_on_errors,
        block_on_invalid_ohlc=config.data_quality.block_on_invalid_ohlc,
        block_on_duplicate_timestamps=config.data_quality.block_on_duplicate_timestamps,
        block_on_missing_required_columns=(
            config.data_quality.block_on_missing_required_columns
        ),
    )


def _enforce_gate(
    result: QualityGateResult,
    *,
    data_path: Path,
    allow_low_quality: bool,
    force: bool,
) -> bool:
    if result.status == QualityGateStatus.APPROVED:
        return False
    if force:
        return True
    if result.status == QualityGateStatus.WARNING and allow_low_quality:
        return True

    action = (
        "Use --allow-low-quality to continue with WARNING data, or --force for "
        "an explicit override."
        if result.status == QualityGateStatus.WARNING
        else "Use --force only if you intentionally want to override this block."
    )
    raise DataQualityGateError(
        (
            f"Quality gate {result.status.value} for {data_path} "
            f"(score {result.score}). Reasons: {_format_reasons(result.reasons)}. "
            f"{action}"
        ),
        result,
    )


def _metadata_for_dataset(
    data_path: Path, dataset_entry: dict[str, Any] | None
) -> dict[str, Any]:
    metadata: dict[str, Any] = dict(dataset_entry or {})
    metadata_path = metadata.get("metadata_path") or str(data_path.with_suffix(".metadata.json"))
    sidecar = Path(str(metadata_path))
    if sidecar.exists():
        sidecar_metadata = json.loads(sidecar.read_text(encoding="utf-8"))
        metadata = {**sidecar_metadata, **metadata}
    return metadata


def _format_reasons(reasons: list[str]) -> str:
    if not reasons:
        return "no specific reason recorded"
    return "; ".join(reasons)

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from market_copilot.data.external.zip_importer import write_external_config
from market_copilot.data.importers.base import normalize_internal_frame, to_float_series
from market_copilot.data.quality.checks import audit_ohlcv
from market_copilot.data.quality.gate import DataQualityGate, QualityGateResult
from market_copilot.data.quality.report import DataQualityReport
from market_copilot.data.resample import resample_ohlcv
from market_copilot.data.storage.catalog import DatasetCatalog
from market_copilot.data.storage.writer import write_dataset


@dataclass(frozen=True)
class HistDataImportResult:
    output_path: Path
    quality_report: DataQualityReport
    gate_result: QualityGateResult
    metadata: dict[str, Any]
    catalog_entry: dict[str, Any]
    config_path: Path | None = None


class HistDataCsvImporter:
    name = "histdata"

    def import_csv(
        self,
        path: Path | str,
        *,
        source_timezone: str = "America/New_York",
        target_timezone: str = "America/Sao_Paulo",
    ) -> pd.DataFrame:
        raw = pd.read_csv(
            Path(path),
            sep=";",
            header=None,
            names=["datetime", "open", "high", "low", "close", "volume"],
        )
        source_zone = ZoneInfo(source_timezone)
        target_zone = ZoneInfo(target_timezone)
        parsed = pd.to_datetime(raw["datetime"], format="%Y%m%d %H%M%S", errors="coerce")
        timestamps = [
            pd.NaT
            if pd.isna(value)
            else pd.Timestamp(value).tz_localize(source_zone).tz_convert(target_zone)
            for value in parsed
        ]
        frame = pd.DataFrame(
            {
                "timestamp": timestamps,
                "open": to_float_series(raw["open"]),
                "high": to_float_series(raw["high"]),
                "low": to_float_series(raw["low"]),
                "close": to_float_series(raw["close"]),
                "volume": to_float_series(raw["volume"]).fillna(0.0),
            }
        )
        return normalize_internal_frame(frame)


def import_histdata_dataset(
    *,
    input_path: Path | str,
    output_path: Path | str,
    symbol: str,
    source_timezone: str = "America/New_York",
    target_timezone: str = "America/Sao_Paulo",
    resample_rule: str | None = None,
    session_start: str = "09:00",
    session_end: str = "18:00",
    write_config: Path | str | None = None,
    catalog: DatasetCatalog | None = None,
) -> HistDataImportResult:
    source_path = Path(input_path)
    output = Path(output_path)
    frame = HistDataCsvImporter().import_csv(
        source_path,
        source_timezone=source_timezone,
        target_timezone=target_timezone,
    )
    timeframe = "1m"
    if resample_rule:
        frame = resample_ohlcv(frame, resample_rule)
        timeframe = resample_rule

    quality = audit_ohlcv(
        frame,
        expected_timeframe=timeframe,
        session_start=session_start,
        session_end=session_end,
        timezone=target_timezone,
    )
    gate_result = DataQualityGate().evaluate(quality)
    metadata = write_dataset(
        frame,
        output,
        symbol=symbol,
        timeframe=timeframe,
        source="histdata",
        timezone=target_timezone,
        quality_report=quality,
        command_used=f"external import-histdata --input {source_path}",
        extra={
            "external_profile": "histdata_fx_indices_1m",
            "provider": "histdata",
            "input_path": str(source_path),
            "source_timezone": source_timezone,
            "target_timezone": target_timezone,
            "resample": resample_rule,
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
            timezone=target_timezone,
            session_start=session_start,
            session_end=session_end,
        )
    return HistDataImportResult(
        output_path=output,
        quality_report=quality,
        gate_result=gate_result,
        metadata=metadata.to_dict(),
        catalog_entry=catalog_entry,
        config_path=config_path,
    )

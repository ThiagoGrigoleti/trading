from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timezone
from pathlib import Path

import pandas as pd

from market_copilot.data.quality.report import DataQualityReport
from market_copilot.data.storage.metadata import DatasetMetadata


def write_dataset(
    frame: pd.DataFrame,
    output_path: Path | str,
    *,
    symbol: str,
    timeframe: str,
    source: str,
    timezone: str,
    quality_report: DataQualityReport,
    command_used: str | None = None,
    extra: dict[str, object] | None = None,
) -> DatasetMetadata:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    serializable = _serializable_frame(frame)
    serializable.to_csv(output, index=False)
    digest = sha256_file(output)
    metadata_path = output.with_suffix(".metadata.json")
    metadata = DatasetMetadata(
        symbol=symbol,
        timeframe=timeframe,
        source=source,
        start=quality_report.first_timestamp,
        end=quality_report.last_timestamp,
        timezone=timezone,
        rows=len(serializable),
        first_timestamp=quality_report.first_timestamp,
        last_timestamp=quality_report.last_timestamp,
        created_at=datetime.now(tz=timezone_utc()).isoformat(),
        command_used=command_used,
        quality_score=quality_report.quality_score,
        warnings=quality_report.warnings,
        errors=quality_report.errors,
        sha256=digest,
        path=str(output),
        metadata_path=str(metadata_path),
        extra=extra or {},
    )
    metadata_path.write_text(
        json.dumps(metadata.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return metadata


def sha256_file(path: Path | str) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def timezone_utc() -> timezone:
    return UTC


def _serializable_frame(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    output["timestamp"] = output["timestamp"].map(lambda value: pd.Timestamp(value).isoformat())
    return output

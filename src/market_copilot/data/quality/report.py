from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class DataQualityReport:
    required_columns_ok: bool
    row_count: int
    first_timestamp: str | None
    last_timestamp: str | None
    timezone_detected: str | None
    duplicate_timestamps_count: int
    invalid_ohlc_count: int
    negative_ohlc_count: int
    missing_values_count: int
    zero_volume_count: int
    out_of_session_count: int
    gaps_count: int
    largest_gap_minutes: float
    suspicious_timezone: bool
    expected_timeframe: str | None
    inferred_timeframe: str | None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    quality_score: int = 100

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def write_quality_report(report: DataQualityReport, path: Path | str) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path

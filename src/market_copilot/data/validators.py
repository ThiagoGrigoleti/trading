from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
PRICE_COLUMNS = ["open", "high", "low", "close"]


class DataValidationError(ValueError):
    """Raised when an OHLCV file violates the data contract."""


@dataclass(frozen=True)
class DataValidationReport:
    is_valid: bool
    rows: int
    errors: list[str] = field(default_factory=list)


def validate_ohlcv_csv(path: Path | str, *, raise_on_error: bool = False) -> DataValidationReport:
    csv_path = Path(path)
    errors: list[str] = []

    if not csv_path.exists():
        errors.append(f"file does not exist: {csv_path}")
        return _finish(errors, rows=0, raise_on_error=raise_on_error)

    try:
        frame = pd.read_csv(csv_path)
    except Exception as exc:  # pragma: no cover - pandas supplies details
        errors.append(f"could not read CSV: {exc}")
        return _finish(errors, rows=0, raise_on_error=raise_on_error)

    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        errors.append(f"missing required columns: {', '.join(missing)}")
        return _finish(errors, rows=len(frame), raise_on_error=raise_on_error)

    timestamps = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True)
    if timestamps.isna().any():
        errors.append("timestamp must be parseable as ISO 8601")
    if timestamps.duplicated().any():
        errors.append("timestamp must not contain duplicates")
    if not timestamps.is_monotonic_increasing:
        errors.append("timestamp must be sorted in increasing order")

    numeric = frame[PRICE_COLUMNS + ["volume"]].apply(pd.to_numeric, errors="coerce")
    if numeric.isna().any().any():
        errors.append("open, high, low, close and volume must be numeric")
    else:
        if (numeric[PRICE_COLUMNS] < 0).any().any():
            errors.append("OHLC prices must be non-negative")
        if (numeric["volume"] < 0).any():
            errors.append("volume must be non-negative")
        if (numeric["high"] < numeric[["open", "close"]].max(axis=1)).any():
            errors.append("high must be greater than or equal to open and close")
        if (numeric["low"] > numeric[["open", "close"]].min(axis=1)).any():
            errors.append("low must be less than or equal to open and close")

    return _finish(errors, rows=len(frame), raise_on_error=raise_on_error)


def _finish(
    errors: list[str], *, rows: int, raise_on_error: bool
) -> DataValidationReport:
    if errors and raise_on_error:
        raise DataValidationError("; ".join(errors))
    return DataValidationReport(is_valid=not errors, rows=rows, errors=errors)

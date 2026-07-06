from __future__ import annotations

from zoneinfo import ZoneInfo

import pandas as pd


def detect_timezone(frame: pd.DataFrame) -> str | None:
    if frame.empty or "timestamp" not in frame:
        return None
    timestamp = pd.Timestamp(frame["timestamp"].dropna().iloc[0])
    tzinfo = timestamp.tzinfo
    return str(tzinfo) if tzinfo is not None else None


def detect_suspicious_timezone(frame: pd.DataFrame, expected_timezone: str) -> bool:
    if frame.empty or "timestamp" not in frame:
        return True
    timestamps = pd.to_datetime(frame["timestamp"], errors="coerce")
    if timestamps.isna().any():
        return True
    first = pd.Timestamp(timestamps.dropna().iloc[0])
    if first.tzinfo is None:
        return True
    expected_offset = pd.Timestamp(first).tz_convert(ZoneInfo(expected_timezone)).utcoffset()
    return bool(first.utcoffset() != expected_offset)

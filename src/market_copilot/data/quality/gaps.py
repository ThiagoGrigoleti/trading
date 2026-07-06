from __future__ import annotations

import pandas as pd


def timeframe_to_minutes(timeframe: str | None) -> float | None:
    if timeframe is None:
        return None
    value = timeframe.strip().lower()
    if value.endswith("m"):
        return float(value[:-1])
    if value.endswith("h"):
        return float(value[:-1]) * 60
    if value.endswith("d"):
        return float(value[:-1]) * 1440
    return None


def detect_timeframe(frame: pd.DataFrame) -> str | None:
    if len(frame) < 2 or "timestamp" not in frame:
        return None
    timestamps = pd.to_datetime(frame["timestamp"], errors="coerce").dropna().drop_duplicates()
    timestamps = timestamps.sort_values()
    if len(timestamps) < 2:
        return None
    minutes = timestamps.diff().dropna().dt.total_seconds().div(60)
    if minutes.empty:
        return None
    common = float(minutes.mode().iloc[0])
    if common >= 1440 and common % 1440 == 0:
        return f"{int(common // 1440)}d"
    if common >= 60 and common % 60 == 0:
        return f"{int(common // 60)}h"
    return f"{int(common)}m"


def detect_gaps(frame: pd.DataFrame, expected_timeframe: str | None) -> list[float]:
    expected_minutes = timeframe_to_minutes(expected_timeframe)
    if expected_minutes is None or expected_minutes >= 1440 or len(frame) < 2:
        return []
    timestamps = pd.to_datetime(frame["timestamp"], errors="coerce").dropna().drop_duplicates()
    timestamps = timestamps.sort_values()
    gaps: list[float] = []
    prior = None
    for timestamp in timestamps:
        if prior is not None:
            gap_minutes = (timestamp - prior).total_seconds() / 60
            if timestamp.date() == prior.date() and gap_minutes > expected_minutes * 1.5:
                gaps.append(gap_minutes)
        prior = timestamp
    return gaps

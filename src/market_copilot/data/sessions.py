"""Session (pregão) separation utilities.

Everything here is timezone-aware and never mutates the input frame in place.
Naive timestamps are treated as belonging to the configured ``timezone`` so the
``session_date`` always reflects the local trading calendar.
"""

from __future__ import annotations

from datetime import date
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from market_copilot.data.quality.gaps import timeframe_to_minutes


def _localized_timestamps(frame: pd.DataFrame, timezone: str) -> pd.Series:
    """Return the ``timestamp`` column as a tz-aware Series in ``timezone``.

    Naive timestamps are localized to ``timezone``; aware timestamps are
    converted to it. The original frame is left untouched.
    """
    tz = ZoneInfo(timezone)
    try:
        series = pd.to_datetime(frame["timestamp"])
    except ValueError:
        # Mixed offsets (e.g. across a DST change): normalize through UTC first.
        series = pd.to_datetime(frame["timestamp"], utc=True)
    if getattr(series.dt, "tz", None) is None:
        return series.dt.tz_localize(tz)
    return series.dt.tz_convert(tz)


def add_session_date(frame: pd.DataFrame, timezone: str) -> pd.DataFrame:
    """Return a copy of ``frame`` with a ``session_date`` column (local date)."""
    result = frame.copy()
    result["session_date"] = _localized_timestamps(result, timezone).dt.date
    return result


def filter_session_hours(
    frame: pd.DataFrame, session_start: str, session_end: str, timezone: str
) -> pd.DataFrame:
    """Keep only candles whose local time is inside ``[session_start, session_end]``."""
    result = frame.copy()
    local = _localized_timestamps(result, timezone)
    minutes = local.dt.hour * 60 + local.dt.minute
    start = _hhmm_to_minutes(session_start)
    end = _hhmm_to_minutes(session_end)
    mask = (minutes >= start) & (minutes <= end)
    return result.loc[mask].reset_index(drop=True)


def split_sessions(
    frame: pd.DataFrame, session_start: str, session_end: str, timezone: str
) -> dict[str, pd.DataFrame]:
    """Split ``frame`` into one DataFrame per trading day (keyed ``YYYY-MM-DD``)."""
    in_session = filter_session_hours(frame, session_start, session_end, timezone)
    with_date = add_session_date(in_session, timezone)
    sessions: dict[str, pd.DataFrame] = {}
    for key, group in with_date.groupby("session_date", sort=True):
        sessions[_date_to_str(key)] = group.reset_index(drop=True)
    return sessions


def get_available_sessions(frame: pd.DataFrame, timezone: str) -> list[str]:
    """Return the sorted list of trading days present in ``frame``."""
    with_date = add_session_date(frame, timezone)
    return sorted({_date_to_str(value) for value in with_date["session_date"]})


def get_session_df(frame: pd.DataFrame, session_date: str | date, timezone: str) -> pd.DataFrame:
    """Return the candles that belong to ``session_date`` (sorted by timestamp)."""
    with_date = add_session_date(frame, timezone)
    target = _coerce_date(session_date)
    mask = with_date["session_date"] == target
    return with_date.loc[mask].sort_values("timestamp").reset_index(drop=True)


def detect_session_gaps(
    frame: pd.DataFrame, expected_timeframe: str | None
) -> list[dict[str, Any]]:
    """Return intra-session gaps larger than ``1.5x`` the expected timeframe."""
    expected = timeframe_to_minutes(expected_timeframe)
    gaps: list[dict[str, Any]] = []
    if expected is None or "timestamp" not in frame or len(frame) < 2:
        return gaps
    timestamps = pd.to_datetime(frame["timestamp"]).sort_values().reset_index(drop=True)
    for index in range(1, len(timestamps)):
        prior = timestamps.iloc[index - 1]
        current = timestamps.iloc[index]
        if prior.date() != current.date():
            continue
        gap_minutes = (current - prior).total_seconds() / 60
        if gap_minutes > expected * 1.5:
            gaps.append(
                {
                    "session_date": _date_to_str(current.date()),
                    "gap_minutes": float(gap_minutes),
                    "after": prior.isoformat(),
                    "before": current.isoformat(),
                }
            )
    return gaps


def _hhmm_to_minutes(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


def _date_to_str(value: Any) -> str:
    return str(pd.Timestamp(value).strftime("%Y-%m-%d"))


def _coerce_date(value: str | date) -> date:
    if isinstance(value, date):
        return value
    stamp = pd.Timestamp(value)
    return date(stamp.year, stamp.month, stamp.day)

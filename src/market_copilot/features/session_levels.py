"""No-lookahead session levels.

Previous-day levels only ever read *completed* prior trading days. Current-day
levels are strictly "so far": highs/lows are running extremes over the candles
handed in, and the initial balance stays ``None`` until its window has fully
elapsed (we prefer ``None`` over false precision).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd

from market_copilot.core.models import SessionLevels
from market_copilot.data.sessions import (
    _coerce_date,
    _localized_timestamps,
    add_session_date,
)
from market_copilot.features.vwap import compute_vwap_so_far

DEFAULT_TIMEZONE = "America/Sao_Paulo"


@dataclass(frozen=True)
class PreviousDayLevels:
    high: float | None = None
    low: float | None = None
    close: float | None = None


def compute_previous_day_levels(
    all_df: pd.DataFrame,
    current_session_date: str | date,
    timezone: str = DEFAULT_TIMEZONE,
) -> PreviousDayLevels:
    """Return high/low/close of the most recent *completed* prior trading day.

    Only candles whose ``session_date`` is strictly before ``current_session_date``
    are considered, so this never touches the current (still open) session nor any
    future candle. Returns all-``None`` when there is no prior day.
    """
    if all_df is None or len(all_df) == 0:
        return PreviousDayLevels()
    with_date = all_df if "session_date" in all_df.columns else add_session_date(all_df, timezone)
    target = _coerce_date(current_session_date)
    prior = with_date[with_date["session_date"] < target]
    if prior.empty:
        return PreviousDayLevels()
    last_date = prior["session_date"].max()
    day = prior[prior["session_date"] == last_date].sort_values("timestamp")
    return PreviousDayLevels(
        high=float(day["high"].max()),
        low=float(day["low"].min()),
        close=float(day["close"].iloc[-1]),
    )


def compute_levels_so_far(
    session_df_until_now: pd.DataFrame,
    previous_day_levels: PreviousDayLevels,
    initial_balance_minutes: int,
    timezone: str = DEFAULT_TIMEZONE,
    session_start: str = "09:00",
) -> SessionLevels:
    """Build the ``SessionLevels`` snapshot visible at the last candle handed in."""
    levels = SessionLevels(
        previous_day_high=previous_day_levels.high,
        previous_day_low=previous_day_levels.low,
        previous_day_close=previous_day_levels.close,
    )
    if session_df_until_now is None or len(session_df_until_now) == 0:
        return levels

    ordered = session_df_until_now.sort_values("timestamp")
    levels.current_day_open = float(ordered["open"].astype(float).iloc[0])
    levels.current_day_high_so_far = float(ordered["high"].astype(float).max())
    levels.current_day_low_so_far = float(ordered["low"].astype(float).min())
    levels.vwap = float(compute_vwap_so_far(ordered).iloc[-1])

    ib_high, ib_low = _initial_balance(
        ordered, initial_balance_minutes, timezone, session_start
    )
    levels.initial_balance_high = ib_high
    levels.initial_balance_low = ib_low
    return levels


def _initial_balance(
    ordered: pd.DataFrame,
    initial_balance_minutes: int,
    timezone: str,
    session_start: str,
) -> tuple[float | None, float | None]:
    local = _localized_timestamps(ordered, timezone)
    start = _session_start_timestamp(local.iloc[-1], session_start, timezone)
    end = start + pd.Timedelta(minutes=initial_balance_minutes)
    if local.iloc[-1] < end:
        # Window not complete yet: prefer None over a misleading partial value.
        return None, None

    window_mask = (local >= start) & (local < end)
    window = ordered.loc[window_mask]
    window_local = local.loc[window_mask]
    if window.empty or not _opening_window_has_full_coverage(window_local, start, end):
        return None, None
    return float(window["high"].astype(float).max()), float(window["low"].astype(float).min())


def _session_start_timestamp(
    current: pd.Timestamp, session_start: str, timezone: str
) -> pd.Timestamp:
    start_time = datetime.strptime(session_start, "%H:%M").time()
    return pd.Timestamp(
        datetime.combine(current.date(), start_time),
        tz=ZoneInfo(timezone),
    )


def _opening_window_has_full_coverage(
    window_local: pd.Series, start: pd.Timestamp, end: pd.Timestamp
) -> bool:
    if len(window_local) < 2 or window_local.iloc[0] != start:
        return False
    step = _infer_step(window_local)
    if step is None:
        return False
    expected_last = end - step
    if window_local.iloc[-1] < expected_last:
        return False
    gaps = window_local.diff().dropna()
    return bool((gaps <= step).all())


def _infer_step(window_local: pd.Series) -> pd.Timedelta | None:
    diffs = window_local.diff().dropna()
    if diffs.empty:
        return None
    positive = diffs[diffs > pd.Timedelta(0)]
    if positive.empty:
        return None
    return positive.min()

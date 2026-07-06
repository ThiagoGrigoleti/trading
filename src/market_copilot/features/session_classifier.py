"""Deterministic, auditable session phase and behavior classification.

Both functions are no-lookahead: phase depends only on the candle's own wall
clock, and behavior depends only on the candles handed in (``session_df_until_now``)
plus already-computed no-lookahead ``levels``.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from market_copilot.core.enums import SessionBehavior, SessionPhase
from market_copilot.core.models import SessionLevels


def classify_session_phase(
    timestamp: Any,
    session_start: str,
    session_end: str,
    session_config: Any | None = None,
) -> SessionPhase:
    """Bucket a timestamp into a coarse session phase using its local wall clock."""
    minute = _minute_of_day(timestamp)
    start = _hhmm(session_start)
    end = _hhmm(session_end)
    if minute is None or start is None or end is None:
        return SessionPhase.UNKNOWN

    if minute < start:
        return SessionPhase.PRE_MARKET
    if minute >= end:
        return SessionPhase.AFTER_HOURS

    opening_minutes = int(_setting(session_config, "opening_minutes", 60))
    closing_minutes = int(_setting(session_config, "closing_minutes", 60))
    morning_end = _hhmm(str(_setting(session_config, "morning_end", "12:00")))
    midday_end = _hhmm(str(_setting(session_config, "midday_end", "14:00")))
    afternoon_end = _hhmm(str(_setting(session_config, "afternoon_end", "17:00")))
    if morning_end is None or midday_end is None or afternoon_end is None:
        return SessionPhase.UNKNOWN

    opening_end = start + opening_minutes
    closing_start = end - closing_minutes
    if minute < opening_end:
        return SessionPhase.OPENING
    if minute >= closing_start:
        return SessionPhase.CLOSING
    if minute < morning_end:
        return SessionPhase.MORNING
    if minute < midday_end:
        return SessionPhase.MIDDAY
    if minute < afternoon_end:
        return SessionPhase.AFTERNOON
    return SessionPhase.AFTERNOON


def classify_session_behavior(
    session_df_until_now: pd.DataFrame,
    levels: SessionLevels,
    session_phase: SessionPhase,
    config: dict[str, Any] | None = None,
) -> tuple[SessionBehavior, list[str]]:
    """Classify how the session is behaving so far. Returns ``(behavior, reasons)``."""
    cfg = config or {}
    near = float(cfg.get("near_points", 100.0))
    strong_ratio = float(cfg.get("strong_body_ratio", 0.55))
    win = int(cfg.get("recent_window", 3))
    climax_body_mult = float(cfg.get("climax_body_mult", 1.4))
    climax_vwap_mult = float(cfg.get("climax_vwap_mult", 2.0))

    if session_df_until_now is None or len(session_df_until_now) < 3:
        return SessionBehavior.UNKNOWN, ["Not enough candles in the session to classify behavior"]

    ordered = session_df_until_now.sort_values("timestamp").reset_index(drop=True)
    opens = ordered["open"].astype(float)
    highs = ordered["high"].astype(float)
    lows = ordered["low"].astype(float)
    closes = ordered["close"].astype(float)

    cur_open = float(opens.iloc[-1])
    cur_high = float(highs.iloc[-1])
    cur_low = float(lows.iloc[-1])
    cur_close = float(closes.iloc[-1])
    rng = cur_high - cur_low
    body_ratio = abs(cur_close - cur_open) / rng if rng > 0 else 0.0
    close_pos = (cur_close - cur_low) / rng if rng > 0 else 0.5

    vwap = levels.vwap
    day_high = levels.current_day_high_so_far
    day_low = levels.current_day_low_so_far
    prev_high = levels.previous_day_high
    prev_low = levels.previous_day_low

    avg_range = float((highs - lows).mean())
    avg_body = float((closes - opens).abs().mean())
    first_range = float(highs.iloc[0] - lows.iloc[0])
    day_range = (day_high - day_low) if (day_high is not None and day_low is not None) else rng

    range_position = 0.5
    if day_high is not None and day_low is not None and day_high > day_low:
        range_position = (cur_close - day_low) / (day_high - day_low)

    recent = ordered.tail(win)
    recent_open = recent["open"].astype(float)
    recent_close = recent["close"].astype(float)
    recent_up = int((recent_close > recent_open).sum())
    recent_down = int((recent_close < recent_open).sum())
    recent_body_mean = float((recent_close - recent_open).abs().mean())
    majority = win // 2 + 1

    last_closes = closes.tail(win)
    first_recent_close = float(last_closes.iloc[0])
    ascending = bool(last_closes.is_monotonic_increasing) and cur_close > first_recent_close
    descending = bool(last_closes.is_monotonic_decreasing) and cur_close < first_recent_close

    above_vwap = vwap is not None and cur_close > vwap
    below_vwap = vwap is not None and cur_close < vwap

    recent_new_high = day_high is not None and float(recent["high"].astype(float).max()) >= day_high
    recent_new_low = day_low is not None and float(recent["low"].astype(float).min()) <= day_low

    # Established extremes exclude the last two candles so a poke + rejection reads
    # as a failed breakout rather than a fresh high.
    established_high = float(highs.iloc[:-2].max())
    established_low = float(lows.iloc[:-2].min())
    ref_up = established_high if prev_high is None else max(established_high, prev_high)
    ref_down = established_low if prev_low is None else min(established_low, prev_low)
    prev_candle_high = float(highs.iloc[-2])
    prev_candle_low = float(lows.iloc[-2])

    expansion = first_range > 0 and day_range >= 1.3 * first_range

    # --- ordered, first-match-wins heuristics ---
    if session_phase == SessionPhase.OPENING:
        strong_up = (
            cur_close > cur_open
            and (vwap is None or cur_close >= vwap)
            and recent_up >= majority
            and close_pos >= 0.5
            and body_ratio >= strong_ratio
            and expansion
        )
        if strong_up:
            return SessionBehavior.STRONG_OPEN_UP, [
                "Opening drive up: bullish body above VWAP with range expansion",
            ]
        strong_down = (
            cur_close < cur_open
            and (vwap is None or cur_close <= vwap)
            and recent_down >= majority
            and close_pos <= 0.5
            and body_ratio >= strong_ratio
            and expansion
        )
        if strong_down:
            return SessionBehavior.STRONG_OPEN_DOWN, [
                "Opening drive down: bearish body below VWAP with range expansion",
            ]

    if prev_candle_high > ref_up and cur_close < ref_up:
        return SessionBehavior.FAILED_BREAKOUT_UP, [
            "Previous candle poked above resistance but price closed back inside",
        ]
    if prev_candle_low < ref_down and cur_close > ref_down:
        return SessionBehavior.FAILED_BREAKOUT_DOWN, [
            "Previous candle poked below support but price closed back inside",
        ]

    if (
        recent_up == len(recent)
        and avg_body > 0
        and recent_body_mean >= climax_body_mult * avg_body
        and vwap is not None
        and (cur_close - vwap) >= climax_vwap_mult * avg_range
    ):
        return SessionBehavior.CLIMAX_UP, [
            "Sequence of strong up candles far above VWAP (possible climax)",
        ]
    if (
        recent_down == len(recent)
        and avg_body > 0
        and recent_body_mean >= climax_body_mult * avg_body
        and vwap is not None
        and (vwap - cur_close) >= climax_vwap_mult * avg_range
    ):
        return SessionBehavior.CLIMAX_DOWN, [
            "Sequence of strong down candles far below VWAP (possible climax)",
        ]

    # Close position inside the current candle: guards against labelling a strong
    # rejection wick as a trend continuation.
    no_up_rejection = close_pos >= 0.4
    no_down_rejection = close_pos <= 0.6

    # TREND is evaluated BEFORE breakout attempts: a sustained directional push that
    # keeps printing fresh extremes is a trend, not an endless "breakout attempt".
    if above_vwap and ascending and recent_new_high and no_up_rejection:
        return SessionBehavior.TREND_UP, ["Higher closes above VWAP with fresh highs"]
    if below_vwap and descending and recent_new_low and no_down_rejection:
        return SessionBehavior.TREND_DOWN, ["Lower closes below VWAP with fresh lows"]

    # BREAKOUT_ATTEMPT requires testing an ESTABLISHED level (a high/low that already
    # stood before the last couple of candles, the previous-day extreme, or the
    # initial balance) and closing near the extreme -- not merely a fresh trend high.
    ib_high = levels.initial_balance_high
    ib_low = levels.initial_balance_low
    closes_near_high = rng > 0 and (cur_high - cur_close) <= 0.4 * rng
    closes_near_low = rng > 0 and (cur_close - cur_low) <= 0.4 * rng
    tests_up = cur_high >= established_high
    tests_up = tests_up or (prev_high is not None and cur_high >= prev_high - near)
    tests_up = tests_up or (ib_high is not None and cur_high >= ib_high - near)
    tests_down = cur_low <= established_low
    tests_down = tests_down or (prev_low is not None and cur_low <= prev_low + near)
    tests_down = tests_down or (ib_low is not None and cur_low <= ib_low + near)
    if tests_up and closes_near_high and (cur_close > cur_open or above_vwap):
        return SessionBehavior.BREAKOUT_ATTEMPT_UP, [
            "Price is testing an established resistance and closing near the top",
        ]
    if tests_down and closes_near_low and (cur_close < cur_open or below_vwap):
        return SessionBehavior.BREAKOUT_ATTEMPT_DOWN, [
            "Price is testing an established support and closing near the bottom",
        ]

    recent4 = ordered.tail(max(win, 4))
    r_high = recent4["high"].astype(float)
    r_low = recent4["low"].astype(float)
    r_open = recent4["open"].astype(float)
    r_close = recent4["close"].astype(float)
    r_span = (r_high - r_low).replace(0, pd.NA)
    mean_body_ratio = float(((r_close - r_open).abs() / r_span).mean(skipna=True))
    direction_move = abs(cur_close - float(closes.iloc[-len(recent4)]))
    if mean_body_ratio <= 0.35 and direction_move <= 0.5 * avg_range:
        return SessionBehavior.CHOP, ["Small overlapping bodies with little net direction"]

    around_vwap = True
    if vwap is not None:
        rc = recent["close"].astype(float)
        around_vwap = bool((rc > vwap).any()) and bool((rc < vwap).any())
    if 0.25 <= range_position <= 0.75 and day_range <= 2.0 * avg_range and around_vwap:
        return SessionBehavior.RANGE, ["Price oscillating around VWAP inside the day range"]

    if session_phase == SessionPhase.OPENING:
        return SessionBehavior.WEAK_OPEN, ["Opening without a clear directional drive"]

    return SessionBehavior.UNKNOWN, ["No dominant behavior detected"]


def _minute_of_day(timestamp: Any) -> int | None:
    try:
        stamp = pd.Timestamp(timestamp)
    except (ValueError, TypeError):
        return None
    if pd.isna(stamp):
        return None
    return int(stamp.hour) * 60 + int(stamp.minute)


def _hhmm(value: str | None) -> int | None:
    if not value or ":" not in value:
        return None
    hour, minute = value.split(":", 1)
    try:
        return int(hour) * 60 + int(minute)
    except ValueError:
        return None


def _setting(config: Any | None, key: str, default: Any) -> Any:
    if config is None:
        return default
    if isinstance(config, dict):
        return config.get(key, default)
    return getattr(config, key, default)

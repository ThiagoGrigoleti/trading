"""Assemble a no-lookahead :class:`MarketContext` for a single decision point.

The builder only ever reads ``all_df`` (for completed previous days) and
``session_df_until_now`` (candles of the current session up to and including the
decision candle). It never peeks at future candles.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from market_copilot.config.settings import AppConfig
from market_copilot.core.enums import LevelKind, SessionPhase
from market_copilot.core.models import MarketContext, MarketLevel, SessionLevels
from market_copilot.features.market_structure import infer_market_regime
from market_copilot.features.session_classifier import (
    classify_session_behavior,
    classify_session_phase,
)
from market_copilot.features.session_levels import (
    compute_levels_so_far,
    compute_previous_day_levels,
)

_MIDDLE_LOW = 0.35
_MIDDLE_HIGH = 0.65


class MarketContextBuilder:
    def __init__(self, config: AppConfig | None = None) -> None:
        self.config = config

    def build_context(
        self,
        all_df: pd.DataFrame,
        session_df_until_now: pd.DataFrame,
        symbol: str,
        timeframe: str,
        timestamp: Any,
        config: AppConfig | None = None,
    ) -> MarketContext:
        cfg = config or self.config
        if cfg is None:
            raise ValueError("MarketContextBuilder requires an AppConfig")

        timezone = cfg.market.timezone
        session_date = _session_date_of(timestamp, timezone)

        previous = compute_previous_day_levels(all_df, session_date, timezone)
        levels = compute_levels_so_far(
            session_df_until_now,
            previous,
            cfg.market.initial_balance_minutes,
            timezone,
            session_start=cfg.market.session_start,
        )

        phase = classify_session_phase(
            timestamp, cfg.market.session_start, cfg.market.session_end, cfg.session
        )
        behavior, notes = classify_session_behavior(
            session_df_until_now,
            levels,
            phase,
            {"near_points": cfg.market.level_near_threshold_points},
        )
        regime = infer_market_regime(session_df_until_now)

        close_price = _last_close(session_df_until_now)
        range_position = _range_position(close_price, levels)
        is_middle = (
            range_position is not None and _MIDDLE_LOW <= range_position <= _MIDDLE_HIGH
        )

        near_threshold = cfg.market.level_near_threshold_points
        market_levels, proximity = _build_levels(close_price, levels, near_threshold)
        volatility = _volatility_estimate(session_df_until_now)

        notes = list(notes)
        if levels.initial_balance_high is None and phase not in _NON_SESSION_PHASES:
            notes.append("Initial balance window not complete yet")
        if levels.previous_day_high is None:
            notes.append("No completed previous session available")

        return MarketContext(
            symbol=symbol,
            timeframe=timeframe,
            regime=regime,
            market_regime=regime,
            candles_seen=len(session_df_until_now),
            candles_available=len(session_df_until_now),
            session_date=session_date,
            timestamp=_to_datetime(timestamp),
            session_phase=phase,
            session_behavior=behavior,
            levels=levels,
            market_levels=market_levels,
            important_levels=[level.price for level in market_levels],
            range_position=range_position,
            volatility_estimate=volatility,
            is_near_day_high=proximity.get(LevelKind.CURRENT_DAY_HIGH_SO_FAR, False),
            is_near_day_low=proximity.get(LevelKind.CURRENT_DAY_LOW_SO_FAR, False),
            is_near_vwap=proximity.get(LevelKind.VWAP, False),
            is_near_previous_day_high=proximity.get(LevelKind.PREVIOUS_DAY_HIGH, False),
            is_near_previous_day_low=proximity.get(LevelKind.PREVIOUS_DAY_LOW, False),
            is_middle_of_range=is_middle,
            notes=notes,
        )


_NON_SESSION_PHASES = {SessionPhase.PRE_MARKET, SessionPhase.AFTER_HOURS, SessionPhase.UNKNOWN}


def market_context_fields(context: MarketContext) -> dict[str, Any]:
    """Flatten a context into the fields persisted in ``decisions.jsonl``/csv."""
    levels = context.levels
    return {
        "session_date": context.session_date.isoformat() if context.session_date else None,
        "session_phase": context.session_phase.value,
        "session_behavior": context.session_behavior.value,
        "range_position": context.range_position,
        "vwap": levels.vwap,
        "previous_day_high": levels.previous_day_high,
        "previous_day_low": levels.previous_day_low,
        "previous_day_close": levels.previous_day_close,
        "current_day_open": levels.current_day_open,
        "current_day_high_so_far": levels.current_day_high_so_far,
        "current_day_low_so_far": levels.current_day_low_so_far,
        "initial_balance_high": levels.initial_balance_high,
        "initial_balance_low": levels.initial_balance_low,
        "is_near_vwap": context.is_near_vwap,
        "is_near_day_high": context.is_near_day_high,
        "is_near_day_low": context.is_near_day_low,
        "is_near_previous_day_high": context.is_near_previous_day_high,
        "is_near_previous_day_low": context.is_near_previous_day_low,
        "is_middle_of_range": context.is_middle_of_range,
        "context_notes": context.notes,
    }


def _session_date_of(timestamp: Any, timezone: str) -> date:
    stamp = pd.Timestamp(timestamp)
    tz = ZoneInfo(timezone)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize(tz)
    else:
        stamp = stamp.tz_convert(tz)
    return date(stamp.year, stamp.month, stamp.day)


def _to_datetime(timestamp: Any) -> datetime | None:
    try:
        stamp = pd.Timestamp(timestamp)
    except (ValueError, TypeError):
        return None
    if pd.isna(stamp):
        return None
    converted: datetime = stamp.to_pydatetime()
    return converted


def _last_close(session_df: pd.DataFrame) -> float | None:
    if session_df is None or len(session_df) == 0:
        return None
    ordered = session_df.sort_values("timestamp")
    return float(ordered["close"].astype(float).iloc[-1])


def _range_position(close_price: float | None, levels: SessionLevels) -> float | None:
    high = levels.current_day_high_so_far
    low = levels.current_day_low_so_far
    if close_price is None or high is None or low is None:
        return None
    if high == low:
        return 0.5
    return (close_price - low) / (high - low)


def _volatility_estimate(session_df: pd.DataFrame) -> float | None:
    if session_df is None or len(session_df) == 0:
        return None
    spans = (session_df["high"].astype(float) - session_df["low"].astype(float)).tail(14)
    return float(spans.mean())


def _build_levels(
    close_price: float | None, levels: SessionLevels, near_threshold: float
) -> tuple[list[MarketLevel], dict[LevelKind, bool]]:
    mapping: list[tuple[LevelKind, float | None]] = [
        (LevelKind.PREVIOUS_DAY_HIGH, levels.previous_day_high),
        (LevelKind.PREVIOUS_DAY_LOW, levels.previous_day_low),
        (LevelKind.PREVIOUS_DAY_CLOSE, levels.previous_day_close),
        (LevelKind.CURRENT_DAY_OPEN, levels.current_day_open),
        (LevelKind.CURRENT_DAY_HIGH_SO_FAR, levels.current_day_high_so_far),
        (LevelKind.CURRENT_DAY_LOW_SO_FAR, levels.current_day_low_so_far),
        (LevelKind.INITIAL_BALANCE_HIGH, levels.initial_balance_high),
        (LevelKind.INITIAL_BALANCE_LOW, levels.initial_balance_low),
        (LevelKind.VWAP, levels.vwap),
    ]
    market_levels: list[MarketLevel] = []
    proximity: dict[LevelKind, bool] = {}
    for kind, price in mapping:
        if price is None:
            continue
        distance = abs(close_price - price) if close_price is not None else None
        is_near = distance is not None and distance <= near_threshold
        proximity[kind] = is_near
        market_levels.append(
            MarketLevel(kind=kind, price=price, distance_points=distance, is_near=is_near)
        )
    return market_levels, proximity

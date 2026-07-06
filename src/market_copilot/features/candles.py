from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from market_copilot.core.models import Candle


class CandleLike(Protocol):
    open: float
    high: float
    low: float
    close: float


def candle_range(candle: CandleLike) -> float:
    return max(candle.high - candle.low, 0.0)


def candle_body(candle: CandleLike) -> float:
    return abs(candle.close - candle.open)


def body_ratio(candle: CandleLike) -> float:
    price_range = candle_range(candle)
    if price_range == 0:
        return 0.0
    return candle_body(candle) / price_range


def is_bullish(candle: CandleLike) -> bool:
    return candle.close > candle.open


def is_bearish(candle: CandleLike) -> bool:
    return candle.close < candle.open


def is_strong_bull_candle(candle: CandleLike, *, min_body_ratio: float = 0.55) -> bool:
    price_range = candle_range(candle)
    if price_range == 0 or not is_bullish(candle):
        return False
    close_location = (candle.close - candle.low) / price_range
    return body_ratio(candle) >= min_body_ratio and close_location >= 0.70


def is_strong_bear_candle(candle: CandleLike, *, min_body_ratio: float = 0.55) -> bool:
    price_range = candle_range(candle)
    if price_range == 0 or not is_bearish(candle):
        return False
    close_location = (candle.high - candle.close) / price_range
    return body_ratio(candle) >= min_body_ratio and close_location >= 0.70


def candle_from_mapping(row: Mapping[str, Any]) -> Candle:
    return Candle(
        timestamp=row["timestamp"],
        open=float(row["open"]),
        high=float(row["high"]),
        low=float(row["low"]),
        close=float(row["close"]),
        volume=float(row["volume"]),
    )

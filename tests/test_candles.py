from market_copilot.core.models import Candle
from market_copilot.features.candles import (
    is_strong_bear_candle,
    is_strong_bull_candle,
)


def test_identifies_strong_bull_candle() -> None:
    candle = Candle(
        timestamp="2026-07-01T09:00:00-03:00",
        open=100.0,
        high=112.0,
        low=99.0,
        close=111.0,
        volume=1200,
    )

    assert is_strong_bull_candle(candle) is True
    assert is_strong_bear_candle(candle) is False


def test_identifies_strong_bear_candle() -> None:
    candle = Candle(
        timestamp="2026-07-01T09:05:00-03:00",
        open=111.0,
        high=112.0,
        low=99.0,
        close=100.0,
        volume=1300,
    )

    assert is_strong_bear_candle(candle) is True
    assert is_strong_bull_candle(candle) is False

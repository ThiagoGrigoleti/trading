from pathlib import Path

import pandas as pd

from market_copilot.config.loader import load_app_config
from market_copilot.features.context_builder import MarketContextBuilder

CONFIG = load_app_config(Path("configs/win_5m.yaml"))


def _frame(bars: list[tuple[float, float, float, float, float]], start: str) -> pd.DataFrame:
    base = pd.Timestamp(start)
    rows = []
    for index, (open_, high, low, close, volume) in enumerate(bars):
        rows.append(
            {
                "timestamp": base + pd.Timedelta(minutes=5 * index),
                "open": open_,
                "high": high,
                "low": low,
                "close": close,
                "volume": volume,
            }
        )
    return pd.DataFrame(rows)


def _build(all_df: pd.DataFrame, session_df: pd.DataFrame):
    builder = MarketContextBuilder(CONFIG)
    timestamp = session_df["timestamp"].iloc[-1]
    return builder.build_context(all_df, session_df, "WIN", "5m", timestamp, CONFIG)


def test_context_has_previous_and_current_levels() -> None:
    day1 = _frame(
        [(120000, 120500, 119500, 120200, 1000), (120200, 120600, 119800, 120100, 1000)],
        "2026-06-30T09:00:00-03:00",
    )
    day2 = _frame(
        [(120100, 120300, 120000, 120200, 1000), (120200, 120400, 120100, 120300, 1000)],
        "2026-07-01T09:00:00-03:00",
    )
    all_df = pd.concat([day1, day2], ignore_index=True)

    context = _build(all_df, day2)

    assert context.levels.previous_day_high == 120600.0
    assert context.levels.previous_day_low == 119500.0
    assert context.levels.current_day_open == 120100.0
    assert context.market_levels  # at least one level built
    assert context.candles_available == 2


def test_is_middle_of_range_true_when_centered() -> None:
    session = _frame(
        [
            (120000, 120100, 119900, 120000, 1000),
            (120000, 120100, 119900, 120000, 1000),
            (120000, 120100, 119900, 120000, 1000),
        ],
        "2026-07-01T09:00:00-03:00",
    )

    context = _build(session, session)

    assert context.range_position is not None
    assert abs(context.range_position - 0.5) < 1e-9
    assert context.is_middle_of_range is True


def test_is_near_vwap_true_when_flat() -> None:
    session = _frame([(120000, 120010, 119990, 120000, 1000)] * 4, "2026-07-01T09:00:00-03:00")

    context = _build(session, session)

    assert context.is_near_vwap is True


def test_is_near_vwap_false_when_far() -> None:
    session = _frame(
        [
            (120000, 120010, 119990, 120000, 5000),
            (120000, 120010, 119990, 120000, 5000),
            (120000, 120010, 119990, 120000, 5000),
            (121500, 121600, 121400, 121500, 100),  # closes far above the VWAP
        ],
        "2026-07-01T09:00:00-03:00",
    )

    context = _build(session, session)

    assert context.levels.vwap is not None
    assert context.is_near_vwap is False


def test_context_does_not_use_future_candles() -> None:
    session = _frame(
        [
            (120000, 120200, 119900, 120100, 1000),
            (120100, 120300, 120000, 120200, 1000),
            (120200, 120400, 120100, 120300, 1000),
        ],
        "2026-07-01T09:00:00-03:00",
    )
    future = _frame(
        [(120300, 130000, 120200, 129000, 9000)],  # same day, later — must be ignored
        "2026-07-01T09:15:00-03:00",
    )
    with_future = pd.concat([session, future], ignore_index=True)

    only = _build(session, session)
    padded = _build(with_future, session)

    assert only.range_position == padded.range_position
    assert only.levels.vwap == padded.levels.vwap
    assert only.levels.current_day_high_so_far == padded.levels.current_day_high_so_far
    assert only.session_behavior == padded.session_behavior

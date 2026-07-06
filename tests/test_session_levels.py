import pandas as pd

from market_copilot.features.session_levels import (
    PreviousDayLevels,
    compute_levels_so_far,
    compute_previous_day_levels,
)

TZ = "America/Sao_Paulo"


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


def test_previous_day_levels_use_only_prior_session() -> None:
    day1 = _frame(
        [(100, 110, 90, 105, 100), (105, 115, 95, 108, 100)],
        "2026-07-01T09:00:00-03:00",
    )
    day2 = _frame(
        [(108, 999999, 50, 200, 100)],  # extreme values that must be ignored
        "2026-07-02T09:00:00-03:00",
    )
    all_df = pd.concat([day1, day2], ignore_index=True)

    levels = compute_previous_day_levels(all_df, "2026-07-02", TZ)

    assert levels.high == 115.0  # from day 1 only
    assert levels.low == 90.0
    assert levels.close == 108.0


def test_previous_day_levels_none_without_prior_day() -> None:
    day1 = _frame([(100, 110, 90, 105, 100)], "2026-07-01T09:00:00-03:00")

    levels = compute_previous_day_levels(day1, "2026-07-01", TZ)

    assert levels == PreviousDayLevels(None, None, None)


def test_current_day_extremes_have_no_lookahead() -> None:
    frame = _frame(
        [
            (100, 105, 99, 102, 100),
            (102, 107, 100, 104, 100),
            (104, 130, 90, 120, 100),  # later spike must not leak backwards
        ],
        "2026-07-01T09:00:00-03:00",
    )

    early = compute_levels_so_far(frame.head(2), PreviousDayLevels(), 60, TZ)
    full = compute_levels_so_far(frame, PreviousDayLevels(), 60, TZ)

    assert early.current_day_high_so_far == 107.0
    assert early.current_day_low_so_far == 99.0
    assert full.current_day_high_so_far == 130.0
    assert full.current_day_low_so_far == 90.0


def test_initial_balance_completes_only_after_window() -> None:
    bars = [(100 + i, 101 + i, 99 + i, 100 + i, 100) for i in range(16)]
    frame = _frame(bars, "2026-07-01T09:00:00-03:00")

    # 6 candles == 25 minutes elapsed (< 60): initial balance not complete yet.
    partial = compute_levels_so_far(frame.head(6), PreviousDayLevels(), 60, TZ)
    assert partial.initial_balance_high is None
    assert partial.initial_balance_low is None

    # 14 candles == 65 minutes elapsed (>= 60): initial balance complete.
    complete = compute_levels_so_far(frame.head(14), PreviousDayLevels(), 60, TZ)
    assert complete.initial_balance_high is not None
    assert complete.initial_balance_low is not None
    # IB window is the first 12 candles (09:00..09:55); highs top out at candle 11.
    assert complete.initial_balance_high == 101 + 11


def test_initial_balance_anchored_to_session_start() -> None:
    bars = [(100 + i, 101 + i, 99 + i, 100 + i, 100) for i in range(16)]
    bars[13] = (113, 999, 112, 114, 100)
    frame = _frame(bars, "2026-07-01T09:00:00-03:00")

    levels = compute_levels_so_far(
        frame,
        PreviousDayLevels(),
        60,
        TZ,
        session_start="09:00",
    )

    assert levels.initial_balance_high == 101 + 11
    assert levels.initial_balance_low == 99


def test_initial_balance_missing_open_window_returns_none_or_warning() -> None:
    bars = [(100 + i, 101 + i, 99 + i, 100 + i, 100) for i in range(14)]
    frame = _frame(bars, "2026-07-01T09:10:00-03:00")

    levels = compute_levels_so_far(
        frame,
        PreviousDayLevels(),
        60,
        TZ,
        session_start="09:00",
    )

    assert levels.initial_balance_high is None
    assert levels.initial_balance_low is None

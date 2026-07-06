import pandas as pd

from market_copilot.data.sessions import add_session_date
from market_copilot.features.vwap import compute_vwap_so_far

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


def test_vwap_accumulates_correctly() -> None:
    frame = _frame(
        [(10, 12, 8, 10, 100), (20, 22, 18, 20, 300)],
        "2026-07-01T09:00:00-03:00",
    )

    vwap = compute_vwap_so_far(frame)

    # First candle: typical == 10.
    assert vwap.iloc[0] == 10.0
    # Second candle: (10*100 + 20*300) / (100 + 300) == 17.5.
    assert vwap.iloc[1] == 17.5


def test_vwap_resets_per_session() -> None:
    frame = _frame(
        [
            (10, 12, 8, 10, 100),
            (10, 12, 8, 10, 100),
            (50, 52, 48, 50, 100),  # first candle of a new day
        ],
        "2026-07-01T09:00:00-03:00",
    )
    # Force the third candle onto the next trading day.
    frame.loc[2, "timestamp"] = pd.Timestamp("2026-07-02T09:00:00-03:00")
    frame = add_session_date(frame, TZ)

    vwap = compute_vwap_so_far(frame)

    # The new session ignores the previous day: VWAP resets to that candle's typical price.
    assert vwap.iloc[2] == 50.0


def test_vwap_handles_zero_volume() -> None:
    frame = _frame(
        [(10, 12, 8, 11, 0), (20, 22, 18, 21, 0)],
        "2026-07-01T09:00:00-03:00",
    )

    vwap = compute_vwap_so_far(frame)

    assert not vwap.isna().any()
    # Fallback to close when no volume has accumulated.
    assert list(vwap) == [11.0, 21.0]

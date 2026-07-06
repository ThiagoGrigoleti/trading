"""No-lookahead VWAP.

``compute_vwap_so_far`` is strictly causal: the value at row ``N`` only uses
candles ``0..N`` because it is built from cumulative sums. When a ``session_date``
column is present the cumulative sums reset at each trading day so a fresh
session never inherits the previous day's volume.
"""

from __future__ import annotations

import pandas as pd


def compute_vwap_so_far(frame: pd.DataFrame) -> pd.Series:
    """Return the running VWAP up to and including each candle.

    Formula: ``typical = (high + low + close) / 3`` and
    ``vwap = cumsum(typical * volume) / cumsum(volume)``.

    Where cumulative volume is zero (e.g. a leading zero-volume candle) the VWAP
    falls back to that candle's ``close`` so the series never contains NaN/inf.
    """
    if frame.empty:
        return pd.Series(dtype="float64")

    high = frame["high"].astype(float)
    low = frame["low"].astype(float)
    close = frame["close"].astype(float)
    volume = frame["volume"].astype(float)
    typical = (high + low + close) / 3.0
    price_volume = typical * volume

    if "session_date" in frame.columns:
        grouper = frame["session_date"]
        cumulative_pv = price_volume.groupby(grouper).cumsum()
        cumulative_volume = volume.groupby(grouper).cumsum()
    else:
        cumulative_pv = price_volume.cumsum()
        cumulative_volume = volume.cumsum()

    vwap = cumulative_pv.divide(cumulative_volume)
    # Fallback to close where no volume has accumulated yet (avoids NaN/inf).
    vwap = vwap.where(cumulative_volume > 0, close)
    return vwap.astype(float)

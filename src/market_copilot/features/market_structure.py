import pandas as pd

from market_copilot.core.enums import MarketRegime


def infer_market_regime(frame: pd.DataFrame, *, lookback: int = 12) -> MarketRegime:
    if len(frame) < 5:
        return MarketRegime.UNKNOWN

    recent = frame.tail(lookback)
    high = float(recent["high"].max())
    low = float(recent["low"].min())
    span = high - low
    if span <= 0:
        return MarketRegime.UNKNOWN

    first_close = float(recent["close"].iloc[0])
    last_close = float(recent["close"].iloc[-1])
    net_change = last_close - first_close
    average_range = float((recent["high"] - recent["low"]).mean())

    if span <= average_range * 1.7:
        return MarketRegime.RANGE
    if average_range > span * 0.45:
        return MarketRegime.VOLATILE
    if net_change > span * 0.35:
        return MarketRegime.TREND_UP
    if net_change < -span * 0.35:
        return MarketRegime.TREND_DOWN
    return MarketRegime.UNKNOWN

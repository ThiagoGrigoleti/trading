import pandas as pd


def session_levels(frame: pd.DataFrame) -> list[float]:
    if frame.empty:
        return []
    return [float(frame["high"].max()), float(frame["low"].min())]


def distance_to_nearest_level(price: float, levels: list[float]) -> float | None:
    if not levels:
        return None
    return min(abs(price - level) for level in levels)

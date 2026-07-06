from __future__ import annotations

import pandas as pd


def resample_ohlcv(
    frame: pd.DataFrame,
    rule: str,
    *,
    drop_incomplete: bool = True,
) -> pd.DataFrame:
    if frame.empty:
        return frame.copy()

    normalized_rule = _normalize_rule(rule)
    working = frame.copy()
    working["timestamp"] = pd.to_datetime(working["timestamp"], errors="coerce")
    working = working.dropna(subset=["timestamp"]).sort_values("timestamp")
    indexed = working.set_index("timestamp")
    counts = indexed["open"].resample(normalized_rule).count()
    resampled = indexed.resample(normalized_rule).agg(
        {
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        }
    )
    if drop_incomplete:
        expected_count = _expected_count(indexed.index, normalized_rule)
        if expected_count is not None:
            resampled = resampled.loc[counts >= expected_count]
    return resampled.dropna().reset_index()


def _normalize_rule(rule: str) -> str:
    lower = rule.lower()
    if lower.endswith("m") and not lower.endswith("min"):
        return f"{lower[:-1]}min"
    return rule


def _expected_count(index: pd.DatetimeIndex, rule: str) -> int | None:
    if len(index) < 2:
        return None
    diffs = index.to_series().diff().dropna()
    positive_diffs = diffs[diffs > pd.Timedelta(0)]
    if positive_diffs.empty:
        return None
    source_step = positive_diffs.min()
    target_step = pd.Timedelta(rule)
    if source_step <= pd.Timedelta(0) or target_step < source_step:
        return None
    return max(int(target_step / source_step), 1)

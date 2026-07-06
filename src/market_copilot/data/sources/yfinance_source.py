from __future__ import annotations

import importlib
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from market_copilot.data.importers.base import normalize_internal_frame, to_float_series


class YFinanceSource:
    name = "yfinance"

    _SUPPORTED_TIMEFRAMES = {"1m", "2m", "5m", "15m", "30m", "60m", "1d"}

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
        timezone: str = "America/Sao_Paulo",
    ) -> pd.DataFrame:
        if timeframe not in self._SUPPORTED_TIMEFRAMES:
            raise ValueError(f"Unsupported yfinance timeframe: {timeframe}")
        try:
            yf = importlib.import_module("yfinance")
        except ImportError as exc:
            raise RuntimeError('yfinance is not installed. Run: pip install -e ".[data]"') from exc

        raw = yf.download(
            tickers=symbol,
            start=start,
            end=end,
            interval=timeframe,
            progress=False,
            auto_adjust=False,
        )
        if raw is None or raw.empty:
            raise ValueError(f"yfinance returned no rows for {symbol} {timeframe}")

        frame = _flatten_yfinance_columns(raw.copy())
        output = pd.DataFrame(
            {
                "timestamp": _normalize_index(frame.index, timezone),
                "open": to_float_series(frame[_column(frame, "Open")]),
                "high": to_float_series(frame[_column(frame, "High")]),
                "low": to_float_series(frame[_column(frame, "Low")]),
                "close": to_float_series(frame[_column(frame, "Close")]),
                "volume": to_float_series(frame[_column(frame, "Volume")]).fillna(0.0),
            }
        )
        if limit is not None:
            output = output.tail(limit)
        return normalize_internal_frame(output)


def _flatten_yfinance_columns(frame: pd.DataFrame) -> pd.DataFrame:
    if isinstance(frame.columns, pd.MultiIndex):
        for level in range(frame.columns.nlevels):
            candidates = frame.columns.get_level_values(level)
            if {"Open", "High", "Low", "Close"}.issubset(set(map(str, candidates))):
                frame.columns = candidates
                return frame
        frame.columns = [
            "_".join(str(part) for part in column if str(part))
            for column in frame.columns
        ]
    return frame


def _column(frame: pd.DataFrame, name: str) -> str:
    for column in frame.columns:
        if str(column).lower() == name.lower():
            return str(column)
    raise ValueError(f"yfinance data missing column: {name}")


def _normalize_index(index: pd.Index, timezone: str) -> pd.Series:
    zone = ZoneInfo(timezone)
    timestamps = pd.to_datetime(index, errors="coerce")
    values = []
    for value in timestamps:
        timestamp = pd.Timestamp(value)
        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        values.append(timestamp.tz_convert(zone))
    return pd.Series(values)

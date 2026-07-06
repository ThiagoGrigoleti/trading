from __future__ import annotations

import importlib
from datetime import datetime
from typing import Any, cast
from zoneinfo import ZoneInfo

import pandas as pd

from market_copilot.data.importers.base import normalize_internal_frame, to_float_series


class MT5Source:
    name = "mt5"

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
        timezone: str = "America/Sao_Paulo",
    ) -> pd.DataFrame:
        try:
            mt5 = importlib.import_module("MetaTrader5")
        except ImportError as exc:
            raise RuntimeError(
                'MetaTrader5 is not installed. Run: pip install -e ".[mt5]"'
            ) from exc

        if timeframe not in self._timeframes(mt5):
            raise ValueError(f"Unsupported MT5 timeframe: {timeframe}")

        initialized = bool(mt5.initialize())
        if not initialized:
            raise RuntimeError(
                "MetaTrader5 initialize() failed. Open the terminal and log in first."
            )

        try:
            self._ensure_symbol_visible(mt5, symbol)
            mt5_timeframe = self._timeframes(mt5)[timeframe]
            if start is not None and end is not None:
                rates = mt5.copy_rates_range(symbol, mt5_timeframe, start, end)
            else:
                rates = mt5.copy_rates_from_pos(symbol, mt5_timeframe, 0, limit or 1000)
            if rates is None or len(rates) == 0:
                raise ValueError(f"MT5 returned no rows for {symbol} {timeframe}")
            return self._normalize_rates(rates, timezone=timezone, limit=limit)
        finally:
            mt5.shutdown()

    @staticmethod
    def _timeframes(mt5: object) -> dict[str, object]:
        mt5_module = cast(Any, mt5)
        return {
            "1m": mt5_module.TIMEFRAME_M1,
            "2m": mt5_module.TIMEFRAME_M2,
            "5m": mt5_module.TIMEFRAME_M5,
            "15m": mt5_module.TIMEFRAME_M15,
            "30m": mt5_module.TIMEFRAME_M30,
            "60m": mt5_module.TIMEFRAME_H1,
            "1d": mt5_module.TIMEFRAME_D1,
        }

    @staticmethod
    def _ensure_symbol_visible(mt5: object, symbol: str) -> None:
        symbol_info = mt5.symbol_info(symbol) if hasattr(mt5, "symbol_info") else None
        visible = bool(getattr(symbol_info, "visible", False)) if symbol_info is not None else False
        if not visible and hasattr(mt5, "symbol_select"):
            if not bool(mt5.symbol_select(symbol, True)):
                raise RuntimeError(f"MT5 symbol is not visible and could not be selected: {symbol}")

    @staticmethod
    def _normalize_rates(rates: object, *, timezone: str, limit: int | None) -> pd.DataFrame:
        raw = pd.DataFrame(rates)
        if raw.empty:
            raise ValueError("MT5 returned an empty rates table")
        zone = ZoneInfo(timezone)
        timestamps = pd.to_datetime(raw["time"], unit="s", utc=True).dt.tz_convert(zone)
        output = pd.DataFrame(
            {
                "timestamp": timestamps,
                "open": to_float_series(raw["open"]),
                "high": to_float_series(raw["high"]),
                "low": to_float_series(raw["low"]),
                "close": to_float_series(raw["close"]),
                "volume": to_float_series(raw.get("tick_volume", pd.Series([0.0] * len(raw)))),
            }
        )
        if limit is not None:
            output = output.tail(limit)
        return normalize_internal_frame(output)

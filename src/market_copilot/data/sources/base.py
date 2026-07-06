from __future__ import annotations

from datetime import datetime
from typing import Protocol

import pandas as pd


class MarketDataSource(Protocol):
    name: str

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
        timezone: str = "America/Sao_Paulo",
    ) -> pd.DataFrame:
        """Return the internal OHLCV DataFrame contract."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from market_copilot.data.importers.base import importer_from_name


class LocalCsvSource:
    name = "csv"

    def __init__(self, path: Path | None = None, *, importer: str = "generic") -> None:
        self.path = path
        self.importer = importer

    def fetch_ohlcv(
        self,
        symbol: str,
        timeframe: str,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int | None = None,
        timezone: str = "America/Sao_Paulo",
    ) -> pd.DataFrame:
        if self.path is None:
            raise ValueError("LocalCsvSource requires a CSV path")
        frame = importer_from_name(self.importer).import_csv(self.path, timezone=timezone)
        frame_timezone = frame["timestamp"].iloc[0].tz
        if start is not None:
            start_timestamp = pd.Timestamp(start, tz=frame_timezone)
            frame = frame[frame["timestamp"] >= start_timestamp]
        if end is not None:
            end_timestamp = pd.Timestamp(end, tz=frame_timezone)
            frame = frame[frame["timestamp"] <= end_timestamp]
        if limit is not None:
            frame = frame.tail(limit)
        return frame.reset_index(drop=True)

from __future__ import annotations

from pathlib import Path

import pandas as pd

from market_copilot.data.importers.base import (
    build_internal_frame,
    first_column,
    normalized_column_map,
    read_flexible_csv,
)


class TradingViewCsvImporter:
    name = "tradingview"

    def import_csv(self, path: Path | str, *, timezone: str = "America/Sao_Paulo") -> pd.DataFrame:
        raw = read_flexible_csv(path)
        columns = normalized_column_map(raw)
        timestamp_column = first_column(columns, ["time", "Date", "timestamp"])
        return build_internal_frame(
            timestamp_values=raw[timestamp_column],
            open_values=raw[first_column(columns, ["open", "Open"])],
            high_values=raw[first_column(columns, ["high", "High"])],
            low_values=raw[first_column(columns, ["low", "Low"])],
            close_values=raw[first_column(columns, ["close", "Close"])],
            volume_values=raw[first_column(columns, ["Volume", "volume"])],
            timezone=timezone,
        )

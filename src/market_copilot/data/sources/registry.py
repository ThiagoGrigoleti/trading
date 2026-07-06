from __future__ import annotations

from pathlib import Path

from market_copilot.data.sources.base import MarketDataSource
from market_copilot.data.sources.local_csv_source import LocalCsvSource
from market_copilot.data.sources.mt5_source import MT5Source
from market_copilot.data.sources.yfinance_source import YFinanceSource


def list_data_sources() -> list[str]:
    return ["csv", "mt5", "yfinance"]


def get_data_source(name: str, **kwargs: object) -> MarketDataSource:
    normalized = name.lower().strip()
    if normalized == "csv":
        path = kwargs.get("path")
        importer = str(kwargs.get("importer", "generic"))
        csv_path = Path(str(path)) if path is not None else None
        return LocalCsvSource(csv_path, importer=importer)
    if normalized == "mt5":
        return MT5Source()
    if normalized == "yfinance":
        return YFinanceSource()
    valid_sources = ", ".join(list_data_sources())
    raise ValueError(f"Unknown data source '{name}'. Valid sources: {valid_sources}")

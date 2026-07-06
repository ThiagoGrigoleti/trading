from __future__ import annotations

from pathlib import Path
from typing import Protocol
from unicodedata import normalize
from zoneinfo import ZoneInfo

import pandas as pd

INTERNAL_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]


class CsvImporter(Protocol):
    name: str

    def import_csv(self, path: Path | str, *, timezone: str = "America/Sao_Paulo") -> pd.DataFrame:
        """Read a CSV file and return the internal OHLCV contract."""


def read_flexible_csv(path: Path | str) -> pd.DataFrame:
    return pd.read_csv(Path(path), sep=None, engine="python")


def normalized_column_map(frame: pd.DataFrame) -> dict[str, str]:
    return {normalize_column_name(column): str(column) for column in frame.columns}


def normalize_column_name(value: object) -> str:
    text = normalize("NFKD", str(value)).encode("ascii", "ignore").decode("ascii")
    for char in [" ", "-", ".", "/", "\\", "(", ")", "[", "]"]:
        text = text.replace(char, "_")
    while "__" in text:
        text = text.replace("__", "_")
    return text.strip("_").lower()


def first_column(columns: dict[str, str], aliases: list[str]) -> str:
    for alias in aliases:
        normalized = normalize_column_name(alias)
        if normalized in columns:
            return columns[normalized]
    raise ValueError(f"Missing required column. Tried: {', '.join(aliases)}")


def build_internal_frame(
    *,
    timestamp_values: object,
    open_values: object,
    high_values: object,
    low_values: object,
    close_values: object,
    volume_values: object,
    timezone: str,
    dayfirst: bool = False,
) -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "timestamp": normalize_timestamps(
                timestamp_values,
                timezone=timezone,
                dayfirst=dayfirst,
            ),
            "open": to_float_series(open_values),
            "high": to_float_series(high_values),
            "low": to_float_series(low_values),
            "close": to_float_series(close_values),
            "volume": to_float_series(volume_values).fillna(0.0),
        }
    )
    return normalize_internal_frame(frame)


def normalize_internal_frame(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.loc[:, INTERNAL_COLUMNS].copy()
    output = output.dropna(subset=["timestamp"])
    output = output.sort_values("timestamp")
    output = output.drop_duplicates(subset=["timestamp"], keep="last")
    return output.reset_index(drop=True)


def normalize_timestamps(
    values: object, *, timezone: str, dayfirst: bool = False
) -> pd.Series:
    zone = ZoneInfo(timezone)
    parsed = pd.to_datetime(values, errors="coerce", dayfirst=dayfirst)
    normalized_values = []
    for value in parsed:
        if pd.isna(value):
            normalized_values.append(pd.NaT)
            continue
        timestamp = pd.Timestamp(value)
        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize(zone)
        else:
            timestamp = timestamp.tz_convert(zone)
        normalized_values.append(timestamp)
    return pd.Series(normalized_values)


def to_float_series(values: object) -> pd.Series:
    series = pd.Series(values)
    if series.dtype == object:
        series = series.astype(str).str.strip().str.replace(" ", "", regex=False)
        has_decimal_comma = series.str.contains(",", regex=False).any()
        if has_decimal_comma:
            series = series.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(series, errors="coerce").astype(float).reset_index(drop=True)


def importer_from_name(name: str) -> CsvImporter:
    normalized = normalize_column_name(name)
    if normalized == "generic":
        from market_copilot.data.importers.generic_csv import GenericCsvImporter

        return GenericCsvImporter()
    if normalized == "profit":
        from market_copilot.data.importers.profit_csv import ProfitCsvImporter

        return ProfitCsvImporter()
    if normalized == "tradingview":
        from market_copilot.data.importers.tradingview_csv import TradingViewCsvImporter

        return TradingViewCsvImporter()
    if normalized == "mt5":
        from market_copilot.data.importers.mt5_csv import MT5CsvImporter

        return MT5CsvImporter()
    raise ValueError("Unknown CSV format. Valid formats: generic, profit, tradingview, mt5")

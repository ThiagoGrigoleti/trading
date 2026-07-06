from __future__ import annotations

from pathlib import Path

import pandas as pd

from market_copilot.data.importers.base import (
    build_internal_frame,
    first_column,
    normalized_column_map,
    read_flexible_csv,
    to_float_series,
)


class MT5CsvImporter:
    name = "mt5"

    def import_csv(self, path: Path | str, *, timezone: str = "America/Sao_Paulo") -> pd.DataFrame:
        raw = read_flexible_csv(path)
        columns = normalized_column_map(raw)
        date_column = first_column(columns, ["Date", "Data"])
        time_column = first_column(columns, ["Time", "Hora"])
        timestamp_values = raw[date_column].astype(str) + " " + raw[time_column].astype(str)
        volume_values = self._volume(raw, columns)
        return build_internal_frame(
            timestamp_values=timestamp_values,
            open_values=raw[first_column(columns, ["Open", "Abertura"])],
            high_values=raw[first_column(columns, ["High", "Maxima", "Máxima"])],
            low_values=raw[first_column(columns, ["Low", "Minima", "Mínima"])],
            close_values=raw[first_column(columns, ["Close", "Fechamento"])],
            volume_values=volume_values,
            timezone=timezone,
        )

    @staticmethod
    def _volume(raw: pd.DataFrame, columns: dict[str, str]) -> pd.Series:
        tick_column = columns.get("tickvol") or columns.get("tick_volume")
        real_column = columns.get("vol") or columns.get("volume")
        if real_column is None and tick_column is None:
            return pd.Series([0.0] * len(raw))
        if real_column is None:
            return to_float_series(raw[tick_column])
        real_volume = to_float_series(raw[real_column])
        if tick_column is None:
            return real_volume.fillna(0.0)
        tick_volume = to_float_series(raw[tick_column]).fillna(0.0)
        return real_volume.where(real_volume > 0, tick_volume).fillna(0.0)

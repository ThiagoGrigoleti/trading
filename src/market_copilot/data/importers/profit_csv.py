from __future__ import annotations

from pathlib import Path

import pandas as pd

from market_copilot.data.importers.base import (
    build_internal_frame,
    first_column,
    normalized_column_map,
    read_flexible_csv,
)


class ProfitCsvImporter:
    name = "profit"

    def import_csv(self, path: Path | str, *, timezone: str = "America/Sao_Paulo") -> pd.DataFrame:
        raw = read_flexible_csv(path)
        columns = normalized_column_map(raw)
        date_column = first_column(columns, ["Data", "Date"])
        time_column = first_column(columns, ["Hora", "Time"])
        timestamp_values = raw[date_column].astype(str) + " " + raw[time_column].astype(str)
        return build_internal_frame(
            timestamp_values=timestamp_values,
            open_values=raw[first_column(columns, ["Abertura", "Open"])],
            high_values=raw[first_column(columns, ["Máxima", "Maxima", "High"])],
            low_values=raw[first_column(columns, ["Mínima", "Minima", "Low"])],
            close_values=raw[first_column(columns, ["Fechamento", "Último", "Ultimo", "Close"])],
            volume_values=raw[first_column(columns, ["Volume", "Quantidade"])],
            timezone=timezone,
            dayfirst=True,
        )

from __future__ import annotations

from pathlib import Path

import pandas as pd

from market_copilot.data.importers.base import (
    build_internal_frame,
    first_column,
    normalized_column_map,
    read_flexible_csv,
)


class GenericCsvImporter:
    name = "generic"

    def import_csv(self, path: Path | str, *, timezone: str = "America/Sao_Paulo") -> pd.DataFrame:
        raw = read_flexible_csv(path)
        columns = normalized_column_map(raw)
        return build_internal_frame(
            timestamp_values=raw[first_column(columns, ["timestamp"])],
            open_values=raw[first_column(columns, ["open"])],
            high_values=raw[first_column(columns, ["high"])],
            low_values=raw[first_column(columns, ["low"])],
            close_values=raw[first_column(columns, ["close"])],
            volume_values=raw[first_column(columns, ["volume"])],
            timezone=timezone,
        )

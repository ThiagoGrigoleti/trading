from pathlib import Path

import pandas as pd

from market_copilot.data.validators import PRICE_COLUMNS, validate_ohlcv_csv


def load_ohlcv_csv(path: Path | str) -> pd.DataFrame:
    validate_ohlcv_csv(path, raise_on_error=True)
    frame = pd.read_csv(Path(path))
    frame["timestamp"] = pd.to_datetime(frame["timestamp"])
    for column in PRICE_COLUMNS + ["volume"]:
        frame[column] = pd.to_numeric(frame[column])
    return frame.sort_values("timestamp").reset_index(drop=True)

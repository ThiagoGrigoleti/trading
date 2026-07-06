import importlib
from datetime import datetime
from types import SimpleNamespace

import pandas as pd
import pytest

from market_copilot.data.sources.yfinance_source import YFinanceSource


def test_yfinance_source_normalizes_mock_dataframe(monkeypatch: pytest.MonkeyPatch) -> None:
    index = pd.date_range("2026-07-01 09:00", periods=2, freq="5min", tz="UTC")
    raw = pd.DataFrame(
        {
            "Open": [1.0, 2.0],
            "High": [2.0, 3.0],
            "Low": [0.5, 1.5],
            "Close": [1.5, 2.5],
            "Volume": [100, 200],
        },
        index=index,
    )
    fake_yf = SimpleNamespace(download=lambda **kwargs: raw)
    monkeypatch.setattr(importlib, "import_module", lambda name: fake_yf)

    frame = YFinanceSource().fetch_ohlcv(
        symbol="^BVSP",
        timeframe="5m",
        start=datetime(2026, 7, 1),
        end=datetime(2026, 7, 2),
        timezone="America/Sao_Paulo",
    )

    assert list(frame.columns) == ["timestamp", "open", "high", "low", "close", "volume"]
    assert frame.loc[0, "open"] == 1.0
    assert str(frame.loc[0, "timestamp"]).endswith("-03:00")


def test_yfinance_source_missing_library_has_friendly_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(name: str):
        if name == "yfinance":
            raise ImportError("missing")
        raise AssertionError(name)

    monkeypatch.setattr(importlib, "import_module", missing)

    with pytest.raises(RuntimeError, match=r'pip install -e "\.\[data\]"'):
        YFinanceSource().fetch_ohlcv(symbol="^BVSP", timeframe="5m")

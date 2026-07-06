import importlib
from datetime import datetime
from types import SimpleNamespace

import pytest

from market_copilot.data.sources.mt5_source import MT5Source


def test_mt5_source_normalizes_mock_rates(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_mt5 = SimpleNamespace(
        TIMEFRAME_M1=1,
        TIMEFRAME_M2=2,
        TIMEFRAME_M5=5,
        TIMEFRAME_M15=15,
        TIMEFRAME_M30=30,
        TIMEFRAME_H1=60,
        TIMEFRAME_D1=1440,
        initialize=lambda: True,
        shutdown=lambda: None,
        symbol_info=lambda symbol: SimpleNamespace(visible=True),
        symbol_select=lambda symbol, selected: True,
        copy_rates_range=lambda symbol, timeframe, start, end: [
            {
                "time": 1782882000,
                "open": 1.0,
                "high": 2.0,
                "low": 0.5,
                "close": 1.5,
                "tick_volume": 123,
            }
        ],
    )
    monkeypatch.setattr(importlib, "import_module", lambda name: fake_mt5)

    frame = MT5Source().fetch_ohlcv(
        symbol="WINQ26",
        timeframe="5m",
        start=datetime(2026, 7, 1),
        end=datetime(2026, 7, 2),
        timezone="America/Sao_Paulo",
    )

    assert frame.loc[0, "open"] == 1.0
    assert frame.loc[0, "volume"] == 123.0
    assert str(frame.loc[0, "timestamp"]).endswith("-03:00")


def test_mt5_source_missing_library_has_friendly_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(name: str):
        if name == "MetaTrader5":
            raise ImportError("missing")
        raise AssertionError(name)

    monkeypatch.setattr(importlib, "import_module", missing)

    with pytest.raises(RuntimeError, match=r'pip install -e "\.\[mt5\]"'):
        MT5Source().fetch_ohlcv(symbol="WINQ26", timeframe="5m")

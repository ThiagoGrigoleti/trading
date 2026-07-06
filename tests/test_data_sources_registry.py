import pytest

from market_copilot.data.sources.registry import get_data_source, list_data_sources


def test_registry_resolves_known_sources() -> None:
    assert set(list_data_sources()) == {"csv", "mt5", "yfinance"}
    assert get_data_source("yfinance").name == "yfinance"
    assert get_data_source("mt5").name == "mt5"


def test_registry_unknown_source_has_clear_error() -> None:
    with pytest.raises(ValueError, match="Valid sources: csv, mt5, yfinance"):
        get_data_source("unknown")

import importlib
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
from typer.testing import CliRunner

from market_copilot.cli import app


def test_cli_fetch_data_uses_mocked_yfinance(
    tmp_path: Path, monkeypatch
) -> None:
    raw = pd.DataFrame(
        {
            "Open": [1.0],
            "High": [2.0],
            "Low": [0.5],
            "Close": [1.5],
            "Volume": [10],
        },
        index=pd.date_range("2026-07-01 09:00", periods=1, freq="5min", tz="UTC"),
    )
    monkeypatch.setattr(
        importlib,
        "import_module",
        lambda name: SimpleNamespace(download=lambda **kwargs: raw),
    )
    monkeypatch.setenv(
        "MARKET_COPILOT_CATALOG_PATH", str(tmp_path / "catalog" / "datasets.json")
    )
    output = tmp_path / "bvsp_5m.csv"

    result = CliRunner().invoke(
        app,
        [
            "fetch-data",
            "--source",
            "yfinance",
            "--symbol",
            "^BVSP",
            "--timeframe",
            "5m",
            "--start",
            "2026-06-01",
            "--end",
            "2026-07-01",
            "--output",
            str(output),
            "--timezone",
            "America/Sao_Paulo",
        ],
    )

    assert result.exit_code == 0
    assert output.exists()

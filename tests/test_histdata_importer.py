from pathlib import Path

import pandas as pd
from typer.testing import CliRunner

from market_copilot.cli import app
from market_copilot.data.external.histdata_source import HistDataCsvImporter
from market_copilot.data.resample import resample_ohlcv


def test_histdata_importer_parses_headerless_semicolon_format(tmp_path: Path) -> None:
    source = tmp_path / "EURUSD_1m.csv"
    source.write_text("20260701 090000;1.1000;1.1010;1.0990;1.1005;10\n", encoding="utf-8")

    frame = HistDataCsvImporter().import_csv(
        source,
        source_timezone="America/New_York",
        target_timezone="America/Sao_Paulo",
    )

    assert list(frame.columns) == ["timestamp", "open", "high", "low", "close", "volume"]
    assert frame.loc[0, "timestamp"].isoformat() == "2026-07-01T10:00:00-03:00"
    assert frame.loc[0, "open"] == 1.1


def test_resample_ohlcv_1m_to_5m_drops_incomplete_last_bucket() -> None:
    timestamps = pd.date_range("2026-07-01T09:00:00-03:00", periods=7, freq="1min")
    frame = pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": [10, 11, 12, 13, 14, 15, 16],
            "high": [11, 12, 13, 14, 15, 16, 17],
            "low": [9, 10, 11, 12, 13, 14, 15],
            "close": [10.5, 11.5, 12.5, 13.5, 14.5, 15.5, 16.5],
            "volume": [1, 2, 3, 4, 5, 6, 7],
        }
    )

    resampled = resample_ohlcv(frame, "5min")

    assert len(resampled) == 1
    assert resampled.loc[0, "timestamp"].isoformat() == "2026-07-01T09:00:00-03:00"
    assert resampled.loc[0, "open"] == 10
    assert resampled.loc[0, "high"] == 15
    assert resampled.loc[0, "low"] == 9
    assert resampled.loc[0, "close"] == 14.5
    assert resampled.loc[0, "volume"] == 15


def test_cli_external_import_histdata_with_fixture(tmp_path: Path, monkeypatch) -> None:
    source = tmp_path / "histdata_1m_sample.csv"
    source.write_text(
        "\n".join(
            [
                "20260701 090000;1.1000;1.1010;1.0990;1.1005;10",
                "20260701 090100;1.1005;1.1020;1.1000;1.1015;20",
                "20260701 090200;1.1015;1.1030;1.1010;1.1025;30",
                "20260701 090300;1.1025;1.1040;1.1020;1.1035;40",
                "20260701 090400;1.1035;1.1050;1.1030;1.1045;50",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    output = tmp_path / "imported" / "eurusd_5m.csv"
    monkeypatch.setenv("MARKET_COPILOT_CATALOG_PATH", str(tmp_path / "catalog.json"))

    result = CliRunner().invoke(
        app,
        [
            "external",
            "import-histdata",
            "--input",
            str(source),
            "--output",
            str(output),
            "--symbol",
            "EURUSD",
            "--source-timezone",
            "America/New_York",
            "--target-timezone",
            "America/Sao_Paulo",
            "--resample",
            "5m",
        ],
    )

    assert result.exit_code == 0
    assert output.exists()
    imported = pd.read_csv(output)
    assert len(imported) == 1
    assert "External HistData import complete" in result.stdout

from pathlib import Path

from market_copilot.data.importers.tradingview_csv import TradingViewCsvImporter


def test_tradingview_importer_normalizes_time_column(tmp_path: Path) -> None:
    source = tmp_path / "tradingview.csv"
    source.write_text(
        "time,open,high,low,close,Volume\n"
        "2026-07-01T09:00:00-03:00,10,12,9,11,500\n",
        encoding="utf-8",
    )

    frame = TradingViewCsvImporter().import_csv(source, timezone="America/Sao_Paulo")

    assert frame.loc[0, "close"] == 11.0
    assert frame.loc[0, "volume"] == 500.0
    assert str(frame.loc[0, "timestamp"]).endswith("-03:00")

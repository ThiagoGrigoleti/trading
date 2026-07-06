from pathlib import Path

from market_copilot.data.importers.mt5_csv import MT5CsvImporter


def test_mt5_importer_prefers_real_volume_when_available(tmp_path: Path) -> None:
    source = tmp_path / "mt5.csv"
    source.write_text(
        "Date,Time,Open,High,Low,Close,TickVol,Vol,Spread\n"
        "2026.07.01,09:00:00,1,3,0.5,2,10,25,0\n",
        encoding="utf-8",
    )

    frame = MT5CsvImporter().import_csv(source, timezone="America/Sao_Paulo")

    assert frame.loc[0, "volume"] == 25.0


def test_mt5_importer_uses_tick_volume_when_real_volume_is_zero(tmp_path: Path) -> None:
    source = tmp_path / "mt5.csv"
    source.write_text(
        "Date,Time,Open,High,Low,Close,TickVol,Vol,Spread\n"
        "2026.07.01,09:00:00,1,3,0.5,2,10,0,0\n",
        encoding="utf-8",
    )

    frame = MT5CsvImporter().import_csv(source, timezone="America/Sao_Paulo")

    assert frame.loc[0, "volume"] == 10.0

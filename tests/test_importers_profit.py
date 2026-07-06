from pathlib import Path

from market_copilot.data.importers.profit_csv import ProfitCsvImporter


def test_profit_importer_normalizes_data_and_hora(tmp_path: Path) -> None:
    source = tmp_path / "profit.csv"
    source.write_text(
        "Data,Hora,Abertura,Máxima,Mínima,Último,Volume\n"
        "01/07/2026,09:00:00,120000,120100,119900,120050,1000\n",
        encoding="utf-8",
    )

    frame = ProfitCsvImporter().import_csv(source, timezone="America/Sao_Paulo")

    assert frame.loc[0, "open"] == 120000.0
    assert frame.loc[0, "high"] == 120100.0
    assert frame.loc[0, "low"] == 119900.0
    assert frame.loc[0, "close"] == 120050.0
    assert frame.loc[0, "volume"] == 1000.0

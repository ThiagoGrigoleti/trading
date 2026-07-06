from pathlib import Path

from market_copilot.data.importers.generic_csv import GenericCsvImporter


def test_generic_importer_normalizes_contract(tmp_path: Path) -> None:
    source = tmp_path / "generic.csv"
    source.write_text(
        "timestamp,open,high,low,close,volume\n"
        "2026-07-01T09:05:00-03:00,2,3,1,2.5,20\n"
        "2026-07-01T09:00:00-03:00,1,2,0.5,1.5,10\n",
        encoding="utf-8",
    )

    frame = GenericCsvImporter().import_csv(source, timezone="America/Sao_Paulo")

    assert list(frame.columns) == ["timestamp", "open", "high", "low", "close", "volume"]
    assert frame["open"].tolist() == [1.0, 2.0]
    assert str(frame["timestamp"].iloc[0]).endswith("-03:00")

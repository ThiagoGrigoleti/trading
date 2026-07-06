import json
from pathlib import Path

import pandas as pd

from market_copilot.data.quality.checks import audit_ohlcv
from market_copilot.data.storage.catalog import DatasetCatalog
from market_copilot.data.storage.writer import write_dataset


def test_metadata_saves_sha256_and_catalog_registers_dataset(tmp_path: Path) -> None:
    frame = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(["2026-07-01T09:00:00-03:00"]),
            "open": [1.0],
            "high": [2.0],
            "low": [0.5],
            "close": [1.5],
            "volume": [10.0],
        }
    )
    report = audit_ohlcv(frame, expected_timeframe="5m")
    output = tmp_path / "win_5m.csv"

    metadata = write_dataset(
        frame,
        output,
        symbol="WIN",
        timeframe="5m",
        source="profit",
        timezone="America/Sao_Paulo",
        quality_report=report,
    )
    catalog = DatasetCatalog(tmp_path / "catalog.json")
    catalog.register_dataset(metadata)

    metadata_json = json.loads(output.with_suffix(".metadata.json").read_text(encoding="utf-8"))
    datasets = catalog.list_datasets()

    assert metadata_json["sha256"]
    assert datasets[0]["id"] == f"WIN_5m_profit_{metadata_json['sha256'][:8]}"
    assert datasets[0]["symbol"] == "WIN"
    assert catalog.find_dataset(symbol="WIN")[0]["path"] == str(output)


def test_catalog_generates_stable_dataset_id(tmp_path: Path) -> None:
    catalog = DatasetCatalog(tmp_path / "catalog.json")
    entry = {
        "symbol": "WIN",
        "timeframe": "5m",
        "source": "profit",
        "sha256": "a1b2c3d4eeeeffff",
        "path": "data/imported/win.csv",
    }

    first = catalog.register_dataset(entry)
    second = catalog.register_dataset(entry)

    assert first["id"] == "WIN_5m_profit_a1b2c3d4"
    assert second["id"] == "WIN_5m_profit_a1b2c3d4"
    assert len(catalog.list_datasets()) == 1

from typer.testing import CliRunner

from market_copilot.cli import app
from market_copilot.data.storage.catalog import DatasetCatalog


def test_cli_list_datasets_does_not_break(tmp_path, monkeypatch) -> None:
    catalog_path = tmp_path / "catalog" / "datasets.json"
    catalog = DatasetCatalog(catalog_path)
    catalog.register_dataset(
        {
            "symbol": "WIN",
            "timeframe": "5m",
            "source": "profit",
            "rows": 1,
            "first_timestamp": "2026-07-01T09:00:00-03:00",
            "last_timestamp": "2026-07-01T09:00:00-03:00",
            "quality_score": 100,
            "path": "data/imported/win.csv",
        }
    )
    monkeypatch.setenv("MARKET_COPILOT_CATALOG_PATH", str(catalog_path))

    result = CliRunner().invoke(app, ["list-datasets"])

    assert result.exit_code == 0
    assert "WIN" in result.stdout

import json
import zipfile
from pathlib import Path

import yaml
from typer.testing import CliRunner

from market_copilot.cli import app
from market_copilot.data.external.zip_importer import import_local_external_dataset
from market_copilot.data.storage.catalog import DatasetCatalog


def test_zip_importer_extracts_csv_normalizes_and_registers(tmp_path: Path) -> None:
    archive = tmp_path / "manual.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(
            "nested/prices.csv",
            "timestamp,open,high,low,close,volume\n"
            "2026-07-01T09:00:00-03:00,120000,120100,119900,120050,1000\n"
            "2026-07-01T09:05:00-03:00,120050,120150,119950,120100,1100\n",
        )
    output = tmp_path / "imported" / "win_kaggle.csv"
    catalog = DatasetCatalog(tmp_path / "catalog.json")

    result = import_local_external_dataset(
        profile_id="kaggle_win_mini_index",
        input_path=archive,
        output_path=output,
        symbol="WIN",
        timeframe="5m",
        timezone="America/Sao_Paulo",
        csv_format="generic",
        file_pattern="*prices.csv",
        catalog=catalog,
    )

    assert output.exists()
    assert result.selected_csv.name == "prices.csv"
    assert result.gate_result.status.value == "APPROVED"
    assert result.catalog_entry["id"].startswith("WIN_5m_kaggle_win_mini_index_")
    assert catalog.list_datasets()[0]["path"] == str(output)
    metadata = json.loads(output.with_suffix(".metadata.json").read_text(encoding="utf-8"))
    assert metadata["extra"]["external_profile"] == "kaggle_win_mini_index"


def test_import_local_writes_replay_config(tmp_path: Path) -> None:
    csv_path = tmp_path / "prices.csv"
    csv_path.write_text(
        "timestamp,open,high,low,close,volume\n"
        "2026-07-01T09:00:00-03:00,120000,120100,119900,120050,1000\n",
        encoding="utf-8",
    )
    output = tmp_path / "imported" / "win_kaggle.csv"
    config_path = tmp_path / "configs" / "win_5m_kaggle.yaml"

    result = import_local_external_dataset(
        profile_id="kaggle_win_mini_index",
        input_path=csv_path,
        output_path=output,
        symbol="WIN",
        timeframe="5m",
        timezone="America/Sao_Paulo",
        csv_format="auto",
        write_config=config_path,
        catalog=DatasetCatalog(tmp_path / "catalog.json"),
    )

    assert result.config_path == config_path
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    assert config["market"]["symbol"] == "WIN"
    assert config["market"]["timeframe"] == "5m"
    assert config["backtest"]["data_path"] == str(output)
    assert config["data_quality"]["allow_low_quality_default"] is False


def test_cli_external_import_local_with_csv_writes_output(
    tmp_path: Path, monkeypatch
) -> None:
    csv_path = tmp_path / "prices.csv"
    csv_path.write_text(
        "timestamp,open,high,low,close,volume\n"
        "2026-07-01T09:00:00-03:00,120000,120100,119900,120050,1000\n",
        encoding="utf-8",
    )
    output = tmp_path / "imported" / "win_kaggle.csv"
    monkeypatch.setenv("MARKET_COPILOT_CATALOG_PATH", str(tmp_path / "catalog.json"))

    result = CliRunner().invoke(
        app,
        [
            "external",
            "import-local",
            "--profile",
            "kaggle_win_mini_index",
            "--input",
            str(csv_path),
            "--output",
            str(output),
            "--symbol",
            "WIN",
            "--timeframe",
            "5m",
            "--timezone",
            "America/Sao_Paulo",
        ],
    )

    assert result.exit_code == 0
    assert output.exists()
    assert "Import complete" in result.stdout

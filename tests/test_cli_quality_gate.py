import json
from pathlib import Path

import pandas as pd
import yaml
from typer.testing import CliRunner

from market_copilot.cli import app
from market_copilot.data.quality.checks import audit_ohlcv
from market_copilot.data.storage.catalog import DatasetCatalog
from market_copilot.data.storage.writer import write_dataset


def test_replay_blocks_bad_dataset_by_default(tmp_path: Path) -> None:
    csv_path = tmp_path / "bad.csv"
    _write_duplicate_csv(csv_path)
    config_path = _write_config(tmp_path, csv_path)

    result = CliRunner().invoke(app, ["replay", "--config", str(config_path)])

    assert result.exit_code == 1
    assert "Quality gate BLOCKED" in result.stdout


def test_replay_allows_warning_with_allow_low_quality(tmp_path: Path) -> None:
    csv_path = tmp_path / "warning.csv"
    _write_warning_csv(csv_path)
    config_path = _write_config(tmp_path, csv_path)
    output = tmp_path / "runs"

    result = CliRunner().invoke(
        app,
        [
            "replay",
            "--config",
            str(config_path),
            "--allow-low-quality",
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 0
    summary = _latest_summary(output)
    assert summary["data_quality"]["gate_status"] == "WARNING"
    assert summary["data_quality"]["override_used"] is True


def test_backtest_blocks_bad_dataset_by_default(tmp_path: Path) -> None:
    csv_path = tmp_path / "bad.csv"
    _write_duplicate_csv(csv_path)
    config_path = _write_config(tmp_path, csv_path)

    result = CliRunner().invoke(app, ["backtest", "--config", str(config_path)])

    assert result.exit_code == 1
    assert "Quality gate BLOCKED" in result.stdout


def test_force_blocked_dataset_records_override(tmp_path: Path) -> None:
    csv_path = tmp_path / "blocked_by_score.csv"
    _write_low_score_valid_csv(csv_path)
    config_path = _write_config(tmp_path, csv_path)
    output = tmp_path / "runs"

    result = CliRunner().invoke(
        app,
        [
            "replay",
            "--config",
            str(config_path),
            "--force",
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 0
    summary = _latest_summary(output)
    assert summary["data_quality"]["gate_status"] == "BLOCKED"
    assert summary["data_quality"]["override_used"] is True


def test_backtest_force_blocked_dataset_records_override(tmp_path: Path) -> None:
    csv_path = tmp_path / "blocked_by_score.csv"
    _write_low_score_valid_csv(csv_path)
    config_path = _write_config(tmp_path, csv_path)
    output = tmp_path / "runs"

    result = CliRunner().invoke(
        app,
        [
            "backtest",
            "--config",
            str(config_path),
            "--force",
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 0
    summary = _latest_summary(output)
    assert summary["data_quality"]["gate_status"] == "BLOCKED"
    assert summary["data_quality"]["override_used"] is True


def test_warning_requires_allow_low_quality_unless_default_true(tmp_path: Path) -> None:
    csv_path = tmp_path / "warning.csv"
    _write_warning_csv(csv_path)
    strict_config_path = _write_config(tmp_path, csv_path)

    strict = CliRunner().invoke(app, ["replay", "--config", str(strict_config_path)])

    assert strict.exit_code == 1
    assert "Quality gate WARNING" in strict.stdout

    default_config_path = _write_config(tmp_path, csv_path, allow_low_quality_default=True)
    output = tmp_path / "runs"

    allowed = CliRunner().invoke(
        app,
        ["replay", "--config", str(default_config_path), "--output", str(output)],
    )

    assert allowed.exit_code == 0
    summary = _latest_summary(output)
    assert summary["data_quality"]["gate_status"] == "WARNING"
    assert summary["data_quality"]["override_used"] is True


def test_backtest_warning_requires_allow_low_quality(tmp_path: Path) -> None:
    csv_path = tmp_path / "warning.csv"
    _write_warning_csv(csv_path)
    config_path = _write_config(tmp_path, csv_path)

    blocked = CliRunner().invoke(app, ["backtest", "--config", str(config_path)])

    assert blocked.exit_code == 1
    assert "Quality gate WARNING" in blocked.stdout

    output = tmp_path / "runs"
    allowed = CliRunner().invoke(
        app,
        [
            "backtest",
            "--config",
            str(config_path),
            "--allow-low-quality",
            "--output",
            str(output),
        ],
    )

    assert allowed.exit_code == 0
    summary = _latest_summary(output)
    assert summary["data_quality"]["gate_status"] == "WARNING"
    assert summary["data_quality"]["override_used"] is True


def test_summary_includes_data_quality(tmp_path: Path) -> None:
    csv_path = tmp_path / "good.csv"
    _write_good_csv(csv_path)
    config_path = _write_config(tmp_path, csv_path)
    output = tmp_path / "runs"

    result = CliRunner().invoke(
        app, ["replay", "--config", str(config_path), "--output", str(output)]
    )

    assert result.exit_code == 0
    summary = _latest_summary(output)
    assert summary["data_quality"]["quality_score"] == 100
    assert summary["data_quality"]["gate_status"] == "APPROVED"
    assert summary["data_quality"]["override_used"] is False


def test_show_dataset_outputs_registered_dataset_id(tmp_path: Path, monkeypatch) -> None:
    dataset_id = _register_catalog_dataset(tmp_path, monkeypatch)

    result = CliRunner().invoke(app, ["show-dataset", "--id", dataset_id])

    assert result.exit_code == 0
    assert dataset_id in result.stdout
    assert "WIN" in result.stdout


def test_replay_dataset_resolves_path_from_catalog(tmp_path: Path, monkeypatch) -> None:
    dataset_id = _register_catalog_dataset(tmp_path, monkeypatch)
    output = tmp_path / "runs"

    result = CliRunner().invoke(
        app,
        ["replay", "--dataset", dataset_id, "--output", str(output)],
    )

    assert result.exit_code == 0
    summary = _latest_summary(output)
    assert summary["dataset_id"] == dataset_id
    assert summary["data_quality"]["dataset_id"] == dataset_id
    assert summary["data_quality"]["dataset_sha256"]


def test_list_datasets_displays_dataset_id(tmp_path: Path, monkeypatch) -> None:
    dataset_id = _register_catalog_dataset(tmp_path, monkeypatch)

    result = CliRunner().invoke(app, ["list-datasets"])

    assert result.exit_code == 0
    assert dataset_id in result.stdout


def _register_catalog_dataset(tmp_path: Path, monkeypatch) -> str:
    csv_path = tmp_path / "win_5m_profit.csv"
    frame = _good_frame()
    quality = audit_ohlcv(frame, expected_timeframe="5m", timezone="America/Sao_Paulo")
    metadata = write_dataset(
        frame,
        csv_path,
        symbol="WIN",
        timeframe="5m",
        source="profit",
        timezone="America/Sao_Paulo",
        quality_report=quality,
    )
    catalog_path = tmp_path / "catalog" / "datasets.json"
    catalog = DatasetCatalog(catalog_path)
    entry = catalog.register_dataset(metadata)
    monkeypatch.setenv("MARKET_COPILOT_CATALOG_PATH", str(catalog_path))
    return str(entry["id"])


def _write_config(
    tmp_path: Path, csv_path: Path, *, allow_low_quality_default: bool = False
) -> Path:
    config = yaml.safe_load(Path("configs/win_5m.yaml").read_text(encoding="utf-8"))
    config["backtest"]["data_path"] = str(csv_path)
    config["data_quality"]["allow_low_quality_default"] = allow_low_quality_default
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path


def _write_good_csv(path: Path) -> None:
    _good_frame().to_csv(path, index=False)


def _write_warning_csv(path: Path) -> None:
    frame = _good_frame(row_count=10)
    frame["volume"] = 0
    frame.to_csv(path, index=False)


def _write_low_score_valid_csv(path: Path) -> None:
    frame = _good_frame(row_count=20)
    frame["volume"] = 0
    frame.to_csv(path, index=False)


def _write_duplicate_csv(path: Path) -> None:
    frame = _good_frame(row_count=3)
    frame.loc[2, "timestamp"] = frame.loc[1, "timestamp"]
    frame.to_csv(path, index=False)


def _good_frame(row_count: int = 10) -> pd.DataFrame:
    base = pd.Timestamp("2026-07-01T09:00:00-03:00")
    rows = []
    for index in range(row_count):
        rows.append(
            {
                "timestamp": (base + pd.Timedelta(minutes=5 * index)).isoformat(),
                "open": 120000 + index * 10,
                "high": 120100 + index * 10,
                "low": 119900 + index * 10,
                "close": 120050 + index * 10,
                "volume": 1000 + index,
            }
        )
    return pd.DataFrame(rows)


def _latest_summary(output: Path) -> dict[str, object]:
    run_dirs = sorted(path for path in output.iterdir() if path.is_dir())
    assert run_dirs
    return json.loads((run_dirs[-1] / "summary.json").read_text(encoding="utf-8"))

import json
from pathlib import Path

from typer.testing import CliRunner

from market_copilot.cli import app

GOOD_DATASET = Path("data/sample/formats/generic_win_5m.csv")
DUPLICATE_DATASET = Path("data/sample/bad/win_5m_duplicate_timestamp.csv")
INVALID_OHLC_DATASET = Path("data/sample/bad/win_5m_invalid_ohlc.csv")
GAP_WARNING_DATASET = Path("data/sample/bad/win_5m_gap_warning.csv")


def test_gate_data_good_dataset_returns_approved() -> None:
    result = _run_gate_data(GOOD_DATASET)

    assert result.exit_code == 0
    assert "APPROVED" in result.stdout
    assert "quality_score" in result.stdout


def test_gate_data_duplicate_timestamp_returns_blocked() -> None:
    result = _run_gate_data(DUPLICATE_DATASET)

    assert result.exit_code == 0
    assert "BLOCKED" in result.stdout
    assert "Duplicate timestamps detected" in result.stdout


def test_gate_data_invalid_ohlc_returns_blocked() -> None:
    result = _run_gate_data(INVALID_OHLC_DATASET)

    assert result.exit_code == 0
    assert "BLOCKED" in result.stdout
    assert "Invalid OHLC candles detected" in result.stdout


def test_gate_data_gap_returns_warning_or_lower_score() -> None:
    result = _run_gate_data(GAP_WARNING_DATASET)

    assert result.exit_code == 0
    assert "Intraday gaps detected" in result.stdout
    assert ("WARNING" in result.stdout) or ("quality_score" in result.stdout)


def test_gate_data_writes_json_output(tmp_path: Path) -> None:
    output = tmp_path / "gate_result.json"

    result = _run_gate_data(GAP_WARNING_DATASET, "--output", str(output))

    assert result.exit_code == 0
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["input_path"] == str(GAP_WARNING_DATASET)
    assert payload["quality_report"]["quality_score"] < 100
    assert payload["gate_result"]["status"] in ["WARNING", "APPROVED"]
    assert payload["generated_at"]


def _run_gate_data(path: Path, *extra_args: str):
    return CliRunner().invoke(
        app,
        [
            "gate-data",
            "--input",
            str(path),
            "--timeframe",
            "5m",
            "--session-start",
            "09:00",
            "--session-end",
            "18:00",
            "--timezone",
            "America/Sao_Paulo",
            *extra_args,
        ],
    )

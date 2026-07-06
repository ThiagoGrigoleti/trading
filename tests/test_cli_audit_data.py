from pathlib import Path

from typer.testing import CliRunner

from market_copilot.cli import app


def test_cli_audit_data_generates_json(tmp_path: Path) -> None:
    source = tmp_path / "ohlcv.csv"
    source.write_text(
        "timestamp,open,high,low,close,volume\n"
        "2026-07-01T09:00:00-03:00,1,2,0.5,1.5,10\n",
        encoding="utf-8",
    )
    output = tmp_path / "quality.json"

    result = CliRunner().invoke(
        app,
        [
            "audit-data",
            "--input",
            str(source),
            "--timeframe",
            "5m",
            "--session-start",
            "09:00",
            "--session-end",
            "18:00",
            "--timezone",
            "America/Sao_Paulo",
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 0
    assert output.exists()
    assert "quality_score" in output.read_text(encoding="utf-8")

from typer.testing import CliRunner

from market_copilot.cli import app
from market_copilot.config.loader import load_app_config
from market_copilot.replay.player import run_replay


def test_cli_doctor_runs_without_error() -> None:
    result = CliRunner().invoke(app, ["doctor"])

    assert result.exit_code == 0
    assert "market-copilot" in result.stdout


def test_cli_report_regenerates_html_for_run(tmp_path) -> None:
    config = load_app_config("configs/win_5m.yaml")
    replay = run_replay(config, output_root=tmp_path / "runs", max_candles=10)
    report_path = replay.run_dir / "report.html"
    report_path.unlink()

    result = CliRunner().invoke(app, ["report", "--run", str(replay.run_dir)])

    assert result.exit_code == 0
    assert report_path.exists()
    assert "report.html" in result.stdout

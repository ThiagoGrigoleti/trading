import json
from pathlib import Path

from typer.testing import CliRunner

from market_copilot.cli import app
from market_copilot.config.loader import load_app_config
from market_copilot.data.validators import validate_ohlcv_csv
from market_copilot.replay.player import run_replay

SAMPLE = Path("data/sample/win_5m_multi_day_trade_sample.csv")
CONFIG = Path("configs/win_5m_multi_day_trade.yaml")


def test_multi_day_trade_sample_generates_trade(tmp_path: Path) -> None:
    validation = validate_ohlcv_csv(SAMPLE)
    assert validation.is_valid

    backtest_output = tmp_path / "backtest-runs"
    backtest = CliRunner().invoke(
        app,
        ["backtest", "--config", str(CONFIG), "--output", str(backtest_output)],
    )

    assert backtest.exit_code == 0
    summary = _latest_summary(backtest_output)
    assert summary["trades_count"] > 0
    assert (backtest_output / _latest_run_dir(backtest_output).name / "trades.csv").exists()

    replay = run_replay(load_app_config(CONFIG), output_root=tmp_path / "replay-runs")
    assert any(decision["status"] == "VALID" for decision in replay.decisions)


def _latest_run_dir(output: Path) -> Path:
    run_dirs = sorted(path for path in output.iterdir() if path.is_dir())
    assert run_dirs
    return run_dirs[-1]


def _latest_summary(output: Path) -> dict[str, object]:
    run_dir = _latest_run_dir(output)
    return json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))

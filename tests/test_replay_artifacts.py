import json
from pathlib import Path

import pandas as pd

from market_copilot.config.loader import load_app_config
from market_copilot.core.enums import DecisionStatus, SetupType, SignalDirection
from market_copilot.core.models import ChecklistResult
from market_copilot.replay.player import run_replay
from market_copilot.strategies.price_action_checklist import PriceActionChecklist


def test_replay_creates_run_folder_with_artifacts(tmp_path):
    config = load_app_config(Path("configs/win_5m.yaml"))

    result = run_replay(config, output_root=tmp_path / "runs", max_candles=10)

    assert result.run_dir.exists()
    assert (result.run_dir / "decisions.jsonl").exists()
    assert (result.run_dir / "decisions.csv").exists()
    assert (result.run_dir / "summary.json").exists()
    assert (result.run_dir / "report.html").exists()

    summary = json.loads((result.run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["total_candles"] == 10
    assert summary["total_decisions"] == 10


def test_replay_decisions_include_doctrine_compliance(tmp_path):
    config = load_app_config(Path("configs/win_5m.yaml"))

    result = run_replay(config, output_root=tmp_path / "runs", max_candles=10)

    assert result.decisions
    first = result.decisions[0]
    assert "doctrine_compliance" in first
    assert first["doctrine_compliance"] is True
    assert first["doctrine_setup_type"] == "NO_TRADE"
    assert "doctrine_violations" in first
    assert "forbidden_terms_found" in first


def test_replay_prefers_native_doctrine_setup_type(tmp_path, monkeypatch):
    config = load_app_config(Path("configs/win_5m.yaml"))

    def native_result(self, frame, context=None):  # type: ignore[no-untyped-def]
        return ChecklistResult(
            status=DecisionStatus.VALID,
            direction=SignalDirection.SHORT,
            setup_type=SetupType.PULLBACK,
            doctrine_setup_type="FAILED_BREAKOUT",
            score=80,
            reasons=["failed breakout returned inside range"],
        )

    monkeypatch.setattr(PriceActionChecklist, "evaluate", native_result)

    result = run_replay(config, output_root=tmp_path / "runs", max_candles=8)

    last = result.decisions[-1]
    assert last["setup_type"] == "PULLBACK"
    assert last["doctrine_setup_type"] == "FAILED_BREAKOUT"
    assert last["doctrine_compliance"] is True


def test_replay_does_not_use_future_candles_for_levels(tmp_path):
    csv_path = tmp_path / "future_spike.csv"
    _write_future_spike_csv(csv_path)
    config = load_app_config(Path("configs/win_5m.yaml"))
    config.backtest.data_path = csv_path

    result = run_replay(config, output_root=tmp_path / "runs")

    records = [
        json.loads(line)
        for line in (result.run_dir / "decisions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 10
    for index, record in enumerate(records, start=1):
        assert record["candle_number"] == index
        assert record["candles_available"] == index
    for record in records[:-1]:
        assert 999999.0 not in record["detected_levels"]


def _write_future_spike_csv(path: Path) -> None:
    rows = []
    base = pd.Timestamp("2026-07-01T09:00:00-03:00")
    for index in range(10):
        high = 100100 + index * 10
        if index == 9:
            high = 999999
        rows.append(
            {
                "timestamp": (base + pd.Timedelta(minutes=5 * index)).isoformat(),
                "open": 100000 + index * 10,
                "high": high,
                "low": 99900 + index * 10,
                "close": 100020 + index * 10,
                "volume": 1000 + index,
            }
        )
    pd.DataFrame(rows).to_csv(path, index=False)

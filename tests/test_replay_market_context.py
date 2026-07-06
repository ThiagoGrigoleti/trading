import json
from pathlib import Path

import pandas as pd
import pytest

from market_copilot.config.loader import load_app_config
from market_copilot.replay.player import ReplaySessionNotFoundError, run_replay

CONTEXT_FIELDS = [
    "session_date",
    "session_phase",
    "session_behavior",
    "range_position",
    "vwap",
    "previous_day_high",
    "previous_day_low",
    "previous_day_close",
    "current_day_open",
    "current_day_high_so_far",
    "current_day_low_so_far",
    "initial_balance_high",
    "initial_balance_low",
    "is_near_vwap",
    "is_middle_of_range",
    "context_notes",
]


def _config():
    return load_app_config(Path("configs/win_5m.yaml"))


def test_replay_writes_context_fields(tmp_path) -> None:
    result = run_replay(_config(), output_root=tmp_path / "runs", max_candles=12)

    records = [
        json.loads(line)
        for line in (result.run_dir / "decisions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert records
    for field in CONTEXT_FIELDS:
        assert field in records[-1]
    assert records[-1]["session_date"] == "2026-07-01"


def test_replay_date_filters_session(tmp_path) -> None:
    result = run_replay(_config(), output_root=tmp_path / "runs", session_date="2026-07-01")

    assert result.decisions
    assert all(row["session_date"] == "2026-07-01" for row in result.decisions)


def test_replay_unknown_date_raises_with_available(tmp_path) -> None:
    with pytest.raises(ReplaySessionNotFoundError) as excinfo:
        run_replay(_config(), output_root=tmp_path / "runs", session_date="1999-01-01")

    assert "2026-07-01" in str(excinfo.value)
    assert excinfo.value.available == ["2026-07-01"]


def test_summary_and_html_include_market_context(tmp_path) -> None:
    result = run_replay(_config(), output_root=tmp_path / "runs", max_candles=12)

    summary = json.loads((result.run_dir / "summary.json").read_text(encoding="utf-8"))
    assert "session_phase_distribution" in summary
    assert "session_behavior_distribution" in summary

    html = (result.run_dir / "report.html").read_text(encoding="utf-8")
    assert "Market Context" in html


def test_replay_context_has_no_lookahead_on_running_extremes(tmp_path) -> None:
    csv_path = tmp_path / "spike.csv"
    _write_spike_csv(csv_path)
    config = _config()
    config.backtest.data_path = csv_path

    result = run_replay(config, output_root=tmp_path / "runs")

    records = [
        json.loads(line)
        for line in (result.run_dir / "decisions.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    # The spike is the last candle; earlier records must never see its high.
    for record in records[:-1]:
        assert record["current_day_high_so_far"] < 999999


def _write_spike_csv(path: Path) -> None:
    rows = []
    base = pd.Timestamp("2026-07-01T09:00:00-03:00")
    for index in range(10):
        high = 120100 + index * 10
        if index == 9:
            high = 999999
        rows.append(
            {
                "timestamp": (base + pd.Timedelta(minutes=5 * index)).isoformat(),
                "open": 120000 + index * 10,
                "high": high,
                "low": 119900 + index * 10,
                "close": 120020 + index * 10,
                "volume": 1000 + index,
            }
        )
    pd.DataFrame(rows).to_csv(path, index=False)

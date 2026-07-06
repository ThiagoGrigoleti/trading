"""End-to-end coverage for the synthetic compact multi-day sample.

The single-day ``win_5m_sample.csv`` leaves previous-day levels at ``None`` and
never exercises the multi-day path. This module drives the real replay player
over ``win_5m_multi_day_sample.csv`` (3 sessions) so previous-day levels, the
initial balance, ``final_levels`` in ``summary.json`` and the enriched HTML
report are all validated on realistic multi-session data.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from market_copilot.config.loader import load_app_config
from market_copilot.data.validators import validate_ohlcv_csv
from market_copilot.replay.player import run_replay

SAMPLE = Path("data/sample/win_5m_multi_day_sample.csv")
CONFIG = Path("configs/win_5m_multi_day.yaml")

DAY1 = "2026-06-29"  # range / chop
DAY2 = "2026-06-30"  # trend up
DAY3 = "2026-07-01"  # failed breakout then trend down

# The compact sample runs 09:00..11:00 (25 five-minute candles per session).
CANDLES_PER_DAY = 25
IB_WINDOW_CANDLES = 12  # 09:00..09:55 == the first 60 minutes


def _config():
    return load_app_config(CONFIG)


def _sample_frame() -> pd.DataFrame:
    frame = pd.read_csv(SAMPLE)
    frame["session_date"] = frame["timestamp"].str.slice(0, 10)
    return frame


def _day_levels(frame: pd.DataFrame, day: str) -> tuple[float, float, float]:
    day_rows = frame[frame["session_date"] == day]
    return (
        float(day_rows["high"].max()),
        float(day_rows["low"].min()),
        float(day_rows["close"].iloc[-1]),
    )


def test_multi_day_sample_passes_validation() -> None:
    report = validate_ohlcv_csv(SAMPLE)

    assert report.is_valid
    assert report.errors == []
    assert report.rows == CANDLES_PER_DAY * 3


def test_sample_exposes_three_sessions() -> None:
    frame = _sample_frame()

    assert sorted(frame["session_date"].unique()) == [DAY1, DAY2, DAY3]


@pytest.mark.parametrize("day, prior_day", [(DAY2, DAY1), (DAY3, DAY2)])
def test_replay_date_uses_previous_day_levels(tmp_path, day, prior_day) -> None:
    frame = _sample_frame()
    prev_high, prev_low, prev_close = _day_levels(frame, prior_day)

    result = run_replay(_config(), output_root=tmp_path / "runs", session_date=day)

    assert result.decisions
    assert all(row["session_date"] == day for row in result.decisions)
    # Previous-day levels are pinned to the completed prior session, every candle.
    assert {row["previous_day_high"] for row in result.decisions} == {prev_high}
    assert {row["previous_day_low"] for row in result.decisions} == {prev_low}
    assert {row["previous_day_close"] for row in result.decisions} == {prev_close}


def test_previous_day_levels_do_not_use_current_day(tmp_path) -> None:
    frame = _sample_frame()
    day1_high, _, _ = _day_levels(frame, DAY1)
    day2_high, _, _ = _day_levels(frame, DAY2)
    # Sanity: day 2 (trend up) makes a strictly higher high than day 1.
    assert day2_high > day1_high

    result = run_replay(_config(), output_root=tmp_path / "runs", session_date=DAY2)

    # Yet day 2's previous-day high never picks up day 2's own (higher) extreme.
    assert {row["previous_day_high"] for row in result.decisions} == {day1_high}


def test_initial_balance_is_causal(tmp_path) -> None:
    frame = _sample_frame()
    day1 = frame[frame["session_date"] == DAY1].reset_index(drop=True)
    window = day1.iloc[:IB_WINDOW_CANDLES]  # only the opening 60 minutes
    ib_high = float(window["high"].max())
    ib_low = float(window["low"].min())

    result = run_replay(_config(), output_root=tmp_path / "runs", session_date=DAY1)
    decisions = result.decisions
    assert len(decisions) == CANDLES_PER_DAY

    # Before the window fully elapses the initial balance is None (no false precision).
    for row in decisions[:IB_WINDOW_CANDLES]:
        assert row["initial_balance_high"] is None
        assert row["initial_balance_low"] is None

    # Once complete, IB is frozen to the opening window: later candles never move it.
    for row in decisions[IB_WINDOW_CANDLES:]:
        assert row["initial_balance_high"] == ib_high
        assert row["initial_balance_low"] == ib_low


def test_replay_summary_exposes_market_context(tmp_path) -> None:
    result = run_replay(_config(), output_root=tmp_path / "runs")

    summary = json.loads((result.run_dir / "summary.json").read_text(encoding="utf-8"))
    assert "market_context" in summary
    context = summary["market_context"]
    for key in [
        "dominant_session_behavior",
        "phase_distribution",
        "behavior_distribution",
        "near_vwap_count",
        "near_day_high_count",
        "near_day_low_count",
        "near_previous_day_high_count",
        "near_previous_day_low_count",
        "middle_of_range_count",
        "final_levels",
    ]:
        assert key in context


def test_replay_summary_final_levels_reflect_last_session(tmp_path) -> None:
    frame = _sample_frame()
    _, _, day2_close = _day_levels(frame, DAY2)

    result = run_replay(_config(), output_root=tmp_path / "runs")

    summary = json.loads((result.run_dir / "summary.json").read_text(encoding="utf-8"))
    final = summary["market_context"]["final_levels"]
    # The full replay ends on day 3, so its previous-day close is day 2's close.
    assert final["previous_day_close"] == day2_close
    assert final["vwap"] is not None
    for key in ["current_day_open", "current_day_high_so_far", "current_day_low_so_far"]:
        assert final[key] is not None


def test_replay_report_has_market_levels_and_proximity_sections(tmp_path) -> None:
    result = run_replay(_config(), output_root=tmp_path / "runs")

    html = (result.run_dir / "report.html").read_text(encoding="utf-8")
    assert "Market Levels" in html
    assert "Proximity" in html
    assert "perto da VWAP" in html
    assert "perto da maxima anterior" in html

"""Backtest engine coverage: it must use the same no-lookahead MarketContext the
replay/copilot uses, and it must never let a future candle leak backwards."""

from pathlib import Path

import pandas as pd

from market_copilot.backtest.engine import _calculate_pnl, run_backtest
from market_copilot.config.loader import load_app_config
from market_copilot.core.enums import SignalDirection
from market_copilot.core.models import BacktestResult, MarketContext
from market_copilot.strategies.price_action_checklist import PriceActionChecklist

SAMPLE = Path("data/sample/win_5m_sample.csv")
CONFIG = Path("configs/win_5m.yaml")


def _config():
    return load_app_config(CONFIG)


def test_backtest_still_runs_on_sample() -> None:
    result = run_backtest(_config())

    assert isinstance(result, BacktestResult)
    assert result.trades  # the single-day sample yields at least one trade


def test_backtest_decisions_include_doctrine_setup_type() -> None:
    result = run_backtest(load_app_config(Path("configs/win_5m_multi_day_trade.yaml")))

    assert result.trades
    assert "doctrine_setup_type" in result.trades[0]
    assert "doctrine_compliance" in result.trades[0]
    assert "forbidden_terms_found" in result.trades[0]
    assert "doctrine_violations" in result.trades[0]


def test_backtest_slippage_is_round_trip() -> None:
    pnl = _calculate_pnl(
        direction=SignalDirection.LONG,
        entry=100.0,
        exit_price=200.0,
        contracts=2,
        point_value=10.0,
        commission_per_contract=1.0,
        slippage_points=3.0,
    )

    gross = (200.0 - 100.0) * 10.0 * 2
    commission_round_trip = 1.0 * 2 * 2
    slippage_round_trip = 3.0 * 10.0 * 2 * 2
    assert pnl == gross - commission_round_trip - slippage_round_trip


def test_backtest_passes_context_to_checklist(monkeypatch) -> None:
    seen: list[object] = []
    original = PriceActionChecklist.evaluate

    def spy(self, frame, context=None):  # type: ignore[no-untyped-def]
        seen.append(context)
        return original(self, frame, context=context)

    monkeypatch.setattr(PriceActionChecklist, "evaluate", spy)

    run_backtest(_config())

    assert seen
    # Every decision the backtest makes is context-aware, like the replay.
    assert all(context is not None for context in seen)
    assert all(isinstance(context, MarketContext) for context in seen)


def test_backtest_has_no_lookahead_on_future_spike(tmp_path) -> None:
    rows = pd.read_csv(SAMPLE)
    normal_path = tmp_path / "normal.csv"
    rows.to_csv(normal_path, index=False)

    spike = rows.copy()
    last = spike.iloc[-1].copy()
    last_ts = pd.Timestamp(last["timestamp"])
    last["timestamp"] = (last_ts + pd.Timedelta(minutes=5)).isoformat()
    last["high"] = 9_999_999
    last["close"] = 9_999_999
    spike = pd.concat([spike, pd.DataFrame([last])], ignore_index=True)
    spike_path = tmp_path / "spike.csv"
    spike.to_csv(spike_path, index=False)

    config_a = _config()
    config_a.backtest.data_path = normal_path
    trades_a = run_backtest(config_a).trades

    config_b = _config()
    config_b.backtest.data_path = spike_path
    trades_b = run_backtest(config_b).trades

    assert trades_a
    # A spike appended at the very end cannot change any earlier decision/trade.
    for trade in ("entry_time", "entry", "exit", "direction"):
        assert trades_a[0][trade] == trades_b[0][trade]

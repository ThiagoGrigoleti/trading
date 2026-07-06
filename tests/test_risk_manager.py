from market_copilot.core.models import RiskPlan
from market_copilot.risk.manager import RiskManager


def test_risk_manager_locks_after_daily_loss() -> None:
    plan = RiskPlan(
        initial_capital=100_000,
        max_risk_per_trade_pct=0.25,
        max_daily_loss_pct=1.0,
        max_trades_per_day=3,
        min_stop_points=100,
        max_stop_points=600,
        min_reward_risk=1.5,
        point_value=0.20,
        min_contracts=1,
        max_contracts=5,
    )
    manager = RiskManager(plan)

    manager.record_trade(pnl=-1_000.0)

    assert manager.can_trade() is False
    assert "daily loss limit reached" in manager.lock_reason()

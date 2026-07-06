from market_copilot.core.models import RiskPlan
from market_copilot.risk.position_sizing import calculate_contracts


class RiskManager:
    def __init__(self, plan: RiskPlan) -> None:
        self.plan = plan
        self.daily_pnl = 0.0
        self.trades_today = 0

    def can_trade(self) -> bool:
        return self.lock_reason() == ""

    def lock_reason(self) -> str:
        max_daily_loss = self.plan.initial_capital * (self.plan.max_daily_loss_pct / 100)
        if self.daily_pnl <= -max_daily_loss:
            return "daily loss limit reached"
        if self.trades_today >= self.plan.max_trades_per_day:
            return "maximum trades per day reached"
        return ""

    def record_trade(self, pnl: float) -> None:
        self.daily_pnl += pnl
        self.trades_today += 1

    def validate_stop_points(self, stop_points: float) -> bool:
        return self.plan.min_stop_points <= stop_points <= self.plan.max_stop_points

    def position_size(self, stop_points: float) -> int:
        if not self.validate_stop_points(stop_points):
            return 0
        return calculate_contracts(
            capital=self.plan.initial_capital + self.daily_pnl,
            max_risk_per_trade_pct=self.plan.max_risk_per_trade_pct,
            stop_points=stop_points,
            point_value=self.plan.point_value,
            min_contracts=self.plan.min_contracts,
            max_contracts=self.plan.max_contracts,
        )

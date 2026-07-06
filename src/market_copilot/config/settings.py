from pathlib import Path

from pydantic import BaseModel, Field

from market_copilot.core.models import RiskPlan


class MarketConfig(BaseModel):
    symbol: str
    timeframe: str
    session_start: str
    session_end: str
    timezone: str
    point_value: float
    tick_size: float
    initial_balance_minutes: int = 60
    level_near_threshold_points: float = 100.0


class SessionConfig(BaseModel):
    opening_minutes: int = 60
    morning_end: str = "12:00"
    midday_end: str = "14:00"
    afternoon_end: str = "17:00"
    closing_minutes: int = 60


class RiskConfig(BaseModel):
    initial_capital: float
    max_risk_per_trade_pct: float
    max_daily_loss_pct: float
    max_trades_per_day: int
    min_stop_points: float
    max_stop_points: float
    min_reward_risk: float
    min_contracts: int
    max_contracts: int


class StrategyConfig(BaseModel):
    name: str = "price_action_checklist"
    min_signal_score: int = Field(default=70, ge=0, le=100)
    avoid_middle_of_range: bool = True
    use_vwap: bool = True
    use_previous_day_levels: bool = True
    penalize_chop: bool = True
    prefer_trend_alignment: bool = True


class BacktestConfig(BaseModel):
    data_path: Path
    commission_per_contract: float = 0
    slippage_points: float = 0


class DataQualityConfig(BaseModel):
    min_score_ok: int = 90
    min_score_warn: int = 70
    block_on_errors: bool = True
    block_on_invalid_ohlc: bool = True
    block_on_duplicate_timestamps: bool = True
    block_on_missing_required_columns: bool = True
    allow_low_quality_default: bool = False


class AppConfig(BaseModel):
    market: MarketConfig
    risk: RiskConfig
    strategy: StrategyConfig
    backtest: BacktestConfig
    session: SessionConfig = Field(default_factory=SessionConfig)
    data_quality: DataQualityConfig = Field(default_factory=DataQualityConfig)

    def to_risk_plan(self) -> RiskPlan:
        return RiskPlan(
            initial_capital=self.risk.initial_capital,
            max_risk_per_trade_pct=self.risk.max_risk_per_trade_pct,
            max_daily_loss_pct=self.risk.max_daily_loss_pct,
            max_trades_per_day=self.risk.max_trades_per_day,
            min_stop_points=self.risk.min_stop_points,
            max_stop_points=self.risk.max_stop_points,
            min_reward_risk=self.risk.min_reward_risk,
            point_value=self.market.point_value,
            min_contracts=self.risk.min_contracts,
            max_contracts=self.risk.max_contracts,
        )

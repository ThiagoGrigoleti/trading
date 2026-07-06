from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from market_copilot.core.enums import (
    DecisionStatus,
    LevelKind,
    MarketRegime,
    SessionBehavior,
    SessionPhase,
    SetupType,
    SignalDirection,
)


class Candle(BaseModel):
    model_config = ConfigDict(frozen=True)

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0

    @field_validator("open", "high", "low", "close", "volume")
    @classmethod
    def values_must_be_non_negative(cls, value: float) -> float:
        if value < 0:
            raise ValueError("OHLCV values must be non-negative")
        return value

    @model_validator(mode="after")
    def high_low_must_contain_body(self) -> Candle:
        if self.high < max(self.open, self.close):
            raise ValueError("high must be greater than or equal to open and close")
        if self.low > min(self.open, self.close):
            raise ValueError("low must be less than or equal to open and close")
        return self


class MarketLevel(BaseModel):
    kind: LevelKind
    price: float
    distance_points: float | None = None
    is_near: bool = False


class SessionLevels(BaseModel):
    previous_day_high: float | None = None
    previous_day_low: float | None = None
    previous_day_close: float | None = None
    current_day_open: float | None = None
    current_day_high_so_far: float | None = None
    current_day_low_so_far: float | None = None
    initial_balance_high: float | None = None
    initial_balance_low: float | None = None
    vwap: float | None = None


class MarketContext(BaseModel):
    symbol: str
    timeframe: str
    # Legacy fields kept for backward compatibility.
    regime: MarketRegime = MarketRegime.UNKNOWN
    candles_seen: int = 0
    session_date: date | None = None
    important_levels: list[float] = Field(default_factory=list)
    # Session-intelligence fields (all no-lookahead, computed up to `timestamp`).
    timestamp: datetime | None = None
    session_phase: SessionPhase = SessionPhase.UNKNOWN
    session_behavior: SessionBehavior = SessionBehavior.UNKNOWN
    market_regime: MarketRegime = MarketRegime.UNKNOWN
    levels: SessionLevels = Field(default_factory=SessionLevels)
    market_levels: list[MarketLevel] = Field(default_factory=list)
    range_position: float | None = None
    volatility_estimate: float | None = None
    candles_available: int = 0
    is_near_day_high: bool = False
    is_near_day_low: bool = False
    is_near_vwap: bool = False
    is_near_previous_day_high: bool = False
    is_near_previous_day_low: bool = False
    is_middle_of_range: bool = False
    notes: list[str] = Field(default_factory=list)


class RiskPlan(BaseModel):
    initial_capital: float
    max_risk_per_trade_pct: float
    max_daily_loss_pct: float
    max_trades_per_day: int
    min_stop_points: float
    max_stop_points: float
    min_reward_risk: float
    point_value: float
    min_contracts: int
    max_contracts: int


class TradeIdea(BaseModel):
    direction: SignalDirection
    setup_type: SetupType
    entry: float
    stop_loss: float
    target: float
    reasons: list[str] = Field(default_factory=list)


class TradeDecision(BaseModel):
    status: DecisionStatus
    direction: SignalDirection = SignalDirection.NONE
    setup_type: SetupType = SetupType.NONE
    doctrine_setup_type: str | None = None
    doctrine_compliance: bool | None = None
    doctrine_violations: list[str] = Field(default_factory=list)
    forbidden_terms_found: list[str] = Field(default_factory=list)
    score: int = 0
    reasons: list[str] = Field(default_factory=list)
    idea: TradeIdea | None = None


class StrategySignal(BaseModel):
    direction: SignalDirection = SignalDirection.NONE
    setup_type: SetupType = SetupType.NONE
    doctrine_setup_type: str | None = None
    doctrine_compliance: bool | None = None
    doctrine_violations: list[str] = Field(default_factory=list)
    forbidden_terms_found: list[str] = Field(default_factory=list)
    entry: float | None = None
    stop_loss: float | None = None
    target: float | None = None
    score: int = 0
    reasons: list[str] = Field(default_factory=list)


class ChecklistResult(BaseModel):
    status: DecisionStatus
    direction: SignalDirection = SignalDirection.NONE
    setup_type: SetupType = SetupType.NONE
    doctrine_setup_type: str | None = None
    doctrine_compliance: bool | None = None
    doctrine_violations: list[str] = Field(default_factory=list)
    forbidden_terms_found: list[str] = Field(default_factory=list)
    score: int = Field(ge=0, le=100)
    reasons: list[str] = Field(default_factory=list)


class BacktestResult(BaseModel):
    total_trades: int
    win_rate: float
    gross_profit: float
    gross_loss: float
    net_result: float
    max_drawdown: float
    average_win: float
    average_loss: float
    profit_factor: float
    expectancy: float
    trades: list[dict[str, Any]] = Field(default_factory=list)

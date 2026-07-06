from __future__ import annotations

from typing import Any

import pandas as pd

from market_copilot.backtest.metrics import calculate_backtest_metrics
from market_copilot.config.settings import AppConfig
from market_copilot.core.enums import DecisionStatus, SignalDirection
from market_copilot.core.models import BacktestResult, MarketContext
from market_copilot.data.csv_loader import load_ohlcv_csv
from market_copilot.data.sessions import add_session_date
from market_copilot.features.context_builder import MarketContextBuilder
from market_copilot.risk.manager import RiskManager
from market_copilot.strategies.price_action_checklist import PriceActionChecklist


def run_backtest(config: AppConfig) -> BacktestResult:
    frame = load_ohlcv_csv(config.backtest.data_path)
    frame = add_session_date(frame, config.market.timezone)
    checklist = PriceActionChecklist(config.risk, config.strategy)
    risk_manager = RiskManager(config.to_risk_plan())
    builder = MarketContextBuilder(config)
    trades: list[dict[str, Any]] = []

    index = 7
    while index < len(frame) - 1 and risk_manager.can_trade():
        visible = frame.iloc[: index + 1]
        # Same no-lookahead context the replay/copilot sees, so both agree.
        context = _build_context(builder, visible, config)
        result = checklist.evaluate(visible, context=context)
        if result.status != DecisionStatus.VALID:
            index += 1
            continue

        entry_row = frame.iloc[index]
        entry = float(entry_row["close"])
        stop_points = config.risk.min_stop_points
        contracts = risk_manager.position_size(stop_points)
        if contracts <= 0:
            index += 1
            continue

        exit_index, exit_price = _simulate_exit(
            frame=frame,
            start_index=index + 1,
            direction=result.direction,
            entry=entry,
            stop_points=stop_points,
            reward_risk=config.risk.min_reward_risk,
        )
        pnl = _calculate_pnl(
            direction=result.direction,
            entry=entry,
            exit_price=exit_price,
            contracts=contracts,
            point_value=config.market.point_value,
            commission_per_contract=config.backtest.commission_per_contract,
            slippage_points=config.backtest.slippage_points,
        )
        trade = {
            "entry_time": _format_timestamp(entry_row["timestamp"]),
            "exit_time": _format_timestamp(frame.iloc[exit_index]["timestamp"]),
            "direction": result.direction.value,
            "setup_type": result.setup_type.value,
            "doctrine_setup_type": result.doctrine_setup_type,
            "doctrine_compliance": result.doctrine_compliance,
            "doctrine_violations": result.doctrine_violations,
            "forbidden_terms_found": result.forbidden_terms_found,
            "contracts": contracts,
            "entry": round(entry, 2),
            "exit": round(exit_price, 2),
            "pnl": round(pnl, 2),
            "score": result.score,
        }
        trades.append(trade)
        risk_manager.record_trade(pnl)
        index = exit_index + 1

    return calculate_backtest_metrics(trades)


def _build_context(
    builder: MarketContextBuilder, visible: pd.DataFrame, config: AppConfig
) -> MarketContext:
    current = visible.iloc[-1]
    current_date = current["session_date"]
    session_visible = visible.loc[visible["session_date"] == current_date]
    return builder.build_context(
        visible,
        session_visible,
        config.market.symbol,
        config.market.timeframe,
        current["timestamp"],
        config,
    )


def _format_timestamp(value: object) -> str:
    timestamp = pd.Timestamp(value)
    return str(timestamp.strftime("%Y-%m-%d %H:%M"))


def _simulate_exit(
    *,
    frame: pd.DataFrame,
    start_index: int,
    direction: SignalDirection,
    entry: float,
    stop_points: float,
    reward_risk: float,
) -> tuple[int, float]:
    target_points = stop_points * reward_risk
    if direction == SignalDirection.LONG:
        stop = entry - stop_points
        target = entry + target_points
    else:
        stop = entry + stop_points
        target = entry - target_points

    final_index = min(start_index + 3, len(frame) - 1)
    for index in range(start_index, final_index + 1):
        row = frame.iloc[index]
        if direction == SignalDirection.LONG:
            if float(row["low"]) <= stop:
                return index, stop
            if float(row["high"]) >= target:
                return index, target
        else:
            if float(row["high"]) >= stop:
                return index, stop
            if float(row["low"]) <= target:
                return index, target
    return final_index, float(frame.iloc[final_index]["close"])


def _calculate_pnl(
    *,
    direction: SignalDirection,
    entry: float,
    exit_price: float,
    contracts: int,
    point_value: float,
    commission_per_contract: float,
    slippage_points: float,
) -> float:
    signed_points = exit_price - entry
    if direction == SignalDirection.SHORT:
        signed_points *= -1
    commission_cost = commission_per_contract * contracts * 2
    slippage_cost = slippage_points * point_value * contracts * 2
    costs = commission_cost + slippage_cost
    return (signed_points * point_value * contracts) - costs

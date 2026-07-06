from __future__ import annotations

from itertools import accumulate
from typing import Any

from market_copilot.core.models import BacktestResult


def calculate_backtest_metrics(trades: list[dict[str, Any]]) -> BacktestResult:
    pnls = [float(trade["pnl"]) for trade in trades]
    wins = [pnl for pnl in pnls if pnl > 0]
    losses = [pnl for pnl in pnls if pnl < 0]
    gross_profit = sum(wins)
    gross_loss = sum(losses)
    total_trades = len(trades)
    win_rate = (len(wins) / total_trades) * 100 if total_trades else 0.0
    average_win = gross_profit / len(wins) if wins else 0.0
    average_loss = gross_loss / len(losses) if losses else 0.0
    profit_factor = gross_profit / abs(gross_loss) if gross_loss else 0.0
    expectancy = sum(pnls) / total_trades if total_trades else 0.0
    max_drawdown = _max_drawdown(pnls)

    return BacktestResult(
        total_trades=total_trades,
        win_rate=round(win_rate, 2),
        gross_profit=round(gross_profit, 2),
        gross_loss=round(gross_loss, 2),
        net_result=round(sum(pnls), 2),
        max_drawdown=round(max_drawdown, 2),
        average_win=round(average_win, 2),
        average_loss=round(average_loss, 2),
        profit_factor=round(profit_factor, 2),
        expectancy=round(expectancy, 2),
        trades=trades,
    )


def _max_drawdown(pnls: list[float]) -> float:
    peak = 0.0
    max_drawdown = 0.0
    for equity in accumulate(pnls):
        peak = max(peak, equity)
        max_drawdown = min(max_drawdown, equity - peak)
    return max_drawdown

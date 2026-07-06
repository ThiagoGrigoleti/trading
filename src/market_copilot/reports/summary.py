from market_copilot.core.models import BacktestResult


def result_as_rows(result: BacktestResult) -> list[tuple[str, str]]:
    return [
        ("total trades", str(result.total_trades)),
        ("win rate", f"{result.win_rate:.2f}%"),
        ("gross profit", f"{result.gross_profit:.2f}"),
        ("gross loss", f"{result.gross_loss:.2f}"),
        ("net result", f"{result.net_result:.2f}"),
        ("max drawdown", f"{result.max_drawdown:.2f}"),
        ("average win", f"{result.average_win:.2f}"),
        ("average loss", f"{result.average_loss:.2f}"),
        ("profit factor", f"{result.profit_factor:.2f}"),
        ("expectancy", f"{result.expectancy:.2f}"),
    ]

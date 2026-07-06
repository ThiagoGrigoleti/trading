from market_copilot.reports.session_report import summarize_decisions


def test_summary_counts_decisions_and_trade_metrics():
    decisions = [
        {"status": "WAIT", "direction": "NONE", "score": 10, "reasons": ["No setup"]},
        {"status": "VALID", "direction": "LONG", "score": 80, "reasons": ["Trend"]},
        {"status": "VALID", "direction": "SHORT", "score": 90, "reasons": ["Trend"]},
        {"status": "INVALID", "direction": "NONE", "score": 20, "reasons": ["Risk lock"]},
    ]
    trades = [{"pnl": 100.0}, {"pnl": -50.0}, {"pnl": 25.0}]

    summary = summarize_decisions(decisions, trades=trades)

    assert summary["total_decisions"] == 4
    assert summary["total_valid"] == 2
    assert summary["total_wait"] == 1
    assert summary["total_invalid"] == 1
    assert summary["valid_long"] == 1
    assert summary["valid_short"] == 1
    assert summary["average_score"] == 50.0
    assert summary["trades_count"] == 3
    assert summary["win_rate"] == 66.67
    assert summary["net_result"] == 75.0
    assert summary["max_drawdown"] == -50.0
    assert summary["most_common_reasons"][0]["reason"] == "Trend"
    assert summary["most_common_reasons"][0]["count"] == 2

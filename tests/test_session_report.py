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


def test_summary_has_doctrine_setup_distribution():
    decisions = [
        {
            "status": "WAIT",
            "direction": "NONE",
            "score": 10,
            "reasons": ["No setup"],
            "doctrine_setup_type": "NO_TRADE",
            "doctrine_compliance": True,
            "doctrine_violations": [],
            "forbidden_terms_found": [],
        },
        {
            "status": "VALID",
            "direction": "LONG",
            "score": 80,
            "reasons": ["Trend"],
            "doctrine_setup_type": "TREND_PULLBACK",
            "doctrine_compliance": True,
            "doctrine_violations": [],
            "forbidden_terms_found": [],
        },
        {
            "status": "INVALID",
            "direction": "NONE",
            "score": 20,
            "reasons": ["Bad setup"],
            "doctrine_setup_type": "MAGIC_PATTERN",
            "doctrine_compliance": False,
            "doctrine_violations": ["setup type is outside the doctrine"],
            "forbidden_terms_found": ["ICT", "order block"],
        },
    ]

    summary = summarize_decisions(decisions)

    assert summary["doctrine_setup_distribution"] == {
        "NO_TRADE": 1,
        "TREND_PULLBACK": 1,
        "MAGIC_PATTERN": 1,
    }
    assert summary["doctrine_compliance_rate"] == 66.67
    assert summary["invalid_setup_rate"] == 33.33
    assert summary["forbidden_terms_count"] == 2


def test_summary_uses_trades_for_doctrine_distribution_when_decisions_are_empty():
    trades = [
        {
            "doctrine_setup_type": "BREAKOUT_WITH_FOLLOW_THROUGH",
            "doctrine_compliance": True,
            "doctrine_violations": [],
            "forbidden_terms_found": [],
            "pnl": 100.0,
        }
    ]

    summary = summarize_decisions([], trades=trades)

    assert summary["doctrine_setup_distribution"] == {
        "BREAKOUT_WITH_FOLLOW_THROUGH": 1
    }
    assert summary["doctrine_compliance_rate"] == 100.0
    assert summary["invalid_setup_rate"] == 0.0
    assert summary["forbidden_terms_count"] == 0

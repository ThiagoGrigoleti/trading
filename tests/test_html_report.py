from market_copilot.reports.html_report import write_html_report


def test_html_report_is_created(tmp_path):
    summary = {
        "symbol": "WIN",
        "timeframe": "5m",
        "total_candles": 2,
        "total_decisions": 2,
        "total_valid": 1,
        "total_wait": 1,
        "total_invalid": 0,
        "valid_long": 1,
        "valid_short": 0,
        "average_score": 45.0,
        "trades_count": 0,
        "most_common_reasons": [{"reason": "No setup", "count": 1}],
        "data_quality": {
            "quality_score": 100,
            "gate_status": "APPROVED",
            "gate_reasons": [],
            "warnings": [],
            "errors": [],
            "override_used": False,
        },
    }
    decisions = [
        {
            "timestamp": "2026-07-01 09:00",
            "status": "WAIT",
            "direction": "NONE",
            "setup_type": "NONE",
            "score": 10,
            "reasons": ["No setup"],
        }
    ]

    output = write_html_report(tmp_path, summary, decisions, trades=[])

    html = output.read_text(encoding="utf-8")
    assert output.name == "report.html"
    assert "Resumo da Sessao" in html
    assert "Data Quality" in html
    assert "APPROVED" in html
    assert "ferramenta educacional" in html
    assert "No setup" in html

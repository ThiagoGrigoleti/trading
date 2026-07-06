import json

from market_copilot.reports.trade_journal import write_decisions_jsonl


def test_journal_writes_valid_jsonl(tmp_path):
    decisions = [
        {
            "timestamp": "2026-07-01 09:00",
            "symbol": "WIN",
            "timeframe": "5m",
            "status": "WAIT",
            "direction": "NONE",
            "setup_type": "NONE",
            "score": 0,
            "reasons": ["Need more candles"],
        }
    ]

    output = write_decisions_jsonl(decisions, tmp_path / "decisions.jsonl")

    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert rows == decisions

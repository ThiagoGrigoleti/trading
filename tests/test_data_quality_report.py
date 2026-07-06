import pandas as pd

from market_copilot.data.quality.checks import audit_ohlcv


def test_audit_detects_duplicates_invalid_ohlc_gaps_and_session() -> None:
    frame = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(
                [
                    "2026-07-01T08:55:00-03:00",
                    "2026-07-01T09:00:00-03:00",
                    "2026-07-01T09:00:00-03:00",
                    "2026-07-01T09:20:00-03:00",
                ]
            ),
            "open": [1.0, 2.0, 2.0, 5.0],
            "high": [2.0, 2.5, 1.0, 6.0],
            "low": [0.5, 1.5, 1.5, 4.0],
            "close": [1.5, 2.2, 2.0, 5.5],
            "volume": [10.0, 0.0, 20.0, 30.0],
        }
    )

    report = audit_ohlcv(
        frame,
        expected_timeframe="5m",
        session_start="09:00",
        session_end="18:00",
        timezone="America/Sao_Paulo",
    )

    assert report.duplicate_timestamps_count == 1
    assert report.invalid_ohlc_count == 1
    assert report.gaps_count == 1
    assert report.out_of_session_count == 1
    assert report.zero_volume_count == 1
    assert report.quality_score < 100
    assert report.errors

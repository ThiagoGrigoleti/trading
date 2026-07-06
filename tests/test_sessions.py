import pandas as pd

from market_copilot.data.sessions import (
    add_session_date,
    detect_session_gaps,
    filter_session_hours,
    get_available_sessions,
    get_session_df,
    split_sessions,
)

TZ = "America/Sao_Paulo"


def _frame(timestamps: list[str]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": [100.0] * len(timestamps),
            "high": [101.0] * len(timestamps),
            "low": [99.0] * len(timestamps),
            "close": [100.5] * len(timestamps),
            "volume": [1000.0] * len(timestamps),
        }
    )


def test_session_date_respects_timezone() -> None:
    # 01:00 UTC on Jul 2 is 22:00 (Jul 1) in Sao Paulo (-03:00).
    frame = _frame(["2026-07-02T01:00:00+00:00", "2026-07-01T23:30:00-03:00"])

    result = add_session_date(frame, TZ)

    assert [str(value) for value in result["session_date"]] == ["2026-07-01", "2026-07-01"]
    # Original frame is untouched.
    assert "session_date" not in frame.columns


def test_filter_session_hours_removes_outside() -> None:
    frame = _frame(
        [
            "2026-07-01T08:00:00-03:00",
            "2026-07-01T09:00:00-03:00",
            "2026-07-01T12:00:00-03:00",
            "2026-07-01T18:00:00-03:00",
            "2026-07-01T19:00:00-03:00",
        ]
    )

    result = filter_session_hours(frame, "09:00", "18:00", TZ)

    kept = [pd.Timestamp(value).strftime("%H:%M") for value in result["timestamp"]]
    assert kept == ["09:00", "12:00", "18:00"]


def test_split_sessions_separates_two_days() -> None:
    frame = _frame(
        [
            "2026-07-01T09:00:00-03:00",
            "2026-07-01T09:05:00-03:00",
            "2026-07-02T09:00:00-03:00",
            "2026-07-02T09:05:00-03:00",
        ]
    )

    sessions = split_sessions(frame, "09:00", "18:00", TZ)

    assert set(sessions.keys()) == {"2026-07-01", "2026-07-02"}
    assert len(sessions["2026-07-01"]) == 2
    assert len(sessions["2026-07-02"]) == 2


def test_available_sessions_and_get_session_df() -> None:
    frame = _frame(
        [
            "2026-07-01T09:00:00-03:00",
            "2026-07-02T09:00:00-03:00",
            "2026-07-02T09:05:00-03:00",
        ]
    )

    assert get_available_sessions(frame, TZ) == ["2026-07-01", "2026-07-02"]
    day = get_session_df(frame, "2026-07-02", TZ)
    assert len(day) == 2


def test_detect_session_gaps_finds_intraday_hole() -> None:
    frame = _frame(
        [
            "2026-07-01T09:00:00-03:00",
            "2026-07-01T09:05:00-03:00",
            "2026-07-01T09:40:00-03:00",  # 35 minute hole
        ]
    )

    gaps = detect_session_gaps(frame, "5m")

    assert len(gaps) == 1
    assert gaps[0]["gap_minutes"] == 35.0

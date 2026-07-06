import pandas as pd

from market_copilot.core.enums import SessionBehavior, SessionPhase
from market_copilot.features.session_classifier import (
    classify_session_behavior,
    classify_session_phase,
)
from market_copilot.features.session_levels import PreviousDayLevels, compute_levels_so_far

TZ = "America/Sao_Paulo"


def _frame(bars: list[tuple[float, float, float, float, float]]) -> pd.DataFrame:
    base = pd.Timestamp("2026-07-01T09:00:00-03:00")
    rows = []
    for index, (open_, high, low, close, volume) in enumerate(bars):
        rows.append(
            {
                "timestamp": base + pd.Timedelta(minutes=5 * index),
                "open": open_,
                "high": high,
                "low": low,
                "close": close,
                "volume": volume,
            }
        )
    return pd.DataFrame(rows)


def _behavior(bars, phase) -> SessionBehavior:
    frame = _frame(bars)
    levels = compute_levels_so_far(frame, PreviousDayLevels(), 60, TZ)
    behavior, _ = classify_session_behavior(frame, levels, phase)
    return behavior


def test_classify_session_phase_boundaries() -> None:
    def phase(hhmm: str) -> SessionPhase:
        return classify_session_phase(f"2026-07-01T{hhmm}:00-03:00", "09:00", "18:00")

    assert phase("08:30") == SessionPhase.PRE_MARKET
    assert phase("09:30") == SessionPhase.OPENING
    assert phase("11:00") == SessionPhase.MORNING
    assert phase("13:00") == SessionPhase.MIDDAY
    assert phase("15:30") == SessionPhase.AFTERNOON
    assert phase("17:30") == SessionPhase.CLOSING
    assert phase("18:30") == SessionPhase.AFTER_HOURS


def test_strong_open_up() -> None:
    bars = [
        (100, 102, 99, 101, 1000),
        (101, 104, 100, 103, 1000),
        (103, 108, 102, 107, 1200),
        (107, 115, 106, 114, 1500),
    ]
    assert _behavior(bars, SessionPhase.OPENING) == SessionBehavior.STRONG_OPEN_UP


def test_strong_open_down() -> None:
    bars = [
        (115, 116, 113, 114, 1000),
        (114, 115, 110, 111, 1000),
        (111, 112, 105, 106, 1200),
        (106, 107, 98, 99, 1500),
    ]
    assert _behavior(bars, SessionPhase.OPENING) == SessionBehavior.STRONG_OPEN_DOWN


def test_breakout_attempt_up() -> None:
    bars = [
        (100, 103, 99, 101, 1000),
        (101, 103, 100, 102, 1000),
        (102, 104, 101, 101, 1000),
        (101, 110, 101, 109, 1500),
    ]
    assert _behavior(bars, SessionPhase.MORNING) == SessionBehavior.BREAKOUT_ATTEMPT_UP


def test_failed_breakout_up() -> None:
    bars = [
        (100, 103, 99, 101, 1000),
        (101, 104, 100, 102, 1000),
        (102, 110, 101, 109, 1200),  # poke above the established high
        (109, 109, 102, 103, 1200),  # close back inside
    ]
    assert _behavior(bars, SessionPhase.MORNING) == SessionBehavior.FAILED_BREAKOUT_UP


def test_chop() -> None:
    bars = [(100, 101, 99, 100, 1000)] * 5
    assert _behavior(bars, SessionPhase.MORNING) == SessionBehavior.CHOP


def test_range() -> None:
    bars = [
        (100, 105, 100, 104, 1000),
        (104, 105, 99, 100, 1000),
        (100, 105, 100, 104, 1000),
        (104, 105, 99, 100, 1000),
        (100, 103, 99, 101, 1000),
    ]
    assert _behavior(bars, SessionPhase.MORNING) == SessionBehavior.RANGE


def test_unknown_when_too_few_candles() -> None:
    bars = [(100, 101, 99, 100, 1000), (100, 101, 99, 100, 1000)]
    frame = _frame(bars)
    levels = compute_levels_so_far(frame, PreviousDayLevels(), 60, TZ)
    behavior, reasons = classify_session_behavior(frame, levels, SessionPhase.OPENING)
    assert behavior == SessionBehavior.UNKNOWN
    assert reasons


# A gentle, sustained push printing fresh extremes each candle: it is a trend, not
# an endless "breakout attempt". These guard the P0 fix (BREAKOUT masking TREND).
_SUSTAINED_UPTREND = [
    (100.0, 101.0, 99.5, 100.8, 1000),
    (100.8, 102.0, 100.5, 101.6, 1000),
    (101.6, 103.0, 101.3, 102.4, 1000),
    (102.4, 104.0, 102.1, 103.2, 1000),
    (103.2, 105.0, 102.9, 104.0, 1000),
    (104.0, 106.0, 103.7, 104.8, 1000),
]
_SUSTAINED_DOWNTREND = [
    (105.0, 106.0, 104.0, 104.2, 1000),
    (104.2, 104.5, 103.0, 103.4, 1000),
    (103.4, 103.7, 102.0, 102.6, 1000),
    (102.6, 102.9, 101.0, 101.8, 1000),
    (101.8, 102.1, 100.0, 101.0, 1000),
    (101.0, 101.3, 99.0, 100.2, 1000),
]


def test_sustained_uptrend_is_trend_up() -> None:
    assert _behavior(_SUSTAINED_UPTREND, SessionPhase.MORNING) == SessionBehavior.TREND_UP


def test_sustained_downtrend_is_trend_down() -> None:
    assert _behavior(_SUSTAINED_DOWNTREND, SessionPhase.MORNING) == SessionBehavior.TREND_DOWN


def test_breakout_attempt_requires_established_level_or_rejection_context() -> None:
    # A fresh high inside a sustained trend must NOT read as a breakout attempt.
    assert (
        _behavior(_SUSTAINED_UPTREND, SessionPhase.MORNING)
        != SessionBehavior.BREAKOUT_ATTEMPT_UP
    )
    # But a candle breaking out of prior congestion (a level that stood for several
    # bars) closing near its top IS a breakout attempt.
    congestion_then_break = [
        (100, 103, 99, 101, 1000),
        (101, 103, 100, 102, 1000),
        (102, 104, 101, 101, 1000),
        (101, 110, 101, 109, 1500),
    ]
    assert (
        _behavior(congestion_then_break, SessionPhase.MORNING)
        == SessionBehavior.BREAKOUT_ATTEMPT_UP
    )

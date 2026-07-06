from pathlib import Path

import pandas as pd

from market_copilot.config.loader import load_app_config
from market_copilot.core.enums import (
    DecisionStatus,
    SessionBehavior,
    SetupType,
    SignalDirection,
)
from market_copilot.core.models import MarketContext
from market_copilot.data.csv_loader import load_ohlcv_csv
from market_copilot.strategies.price_action_checklist import PriceActionChecklist


def _checklist() -> PriceActionChecklist:
    config = load_app_config(Path("configs/win_5m.yaml"))
    return PriceActionChecklist(config.risk, config.strategy)


def _frame(bars: list[tuple[float, float, float, float]]) -> pd.DataFrame:
    base = pd.Timestamp("2026-07-01T09:00:00-03:00")
    rows = [
        {
            "timestamp": base + pd.Timedelta(minutes=5 * index),
            "open": o,
            "high": h,
            "low": low,
            "close": c,
            "volume": 1000,
        }
        for index, (o, h, low, c) in enumerate(bars)
    ]
    return pd.DataFrame(rows)


# A clean rising sequence ending in a strong bull breakout candle -> LONG setup.
_LONG_SETUP = [
    (120000, 120050, 119980, 120040),
    (120040, 120090, 120020, 120080),
    (120080, 120130, 120060, 120120),
    (120120, 120170, 120100, 120160),
    (120160, 120210, 120140, 120200),
    (120200, 120250, 120180, 120240),
    (120240, 120290, 120220, 120280),
    (120280, 120330, 120260, 120320),
    (120320, 120370, 120300, 120360),
    (120360, 120600, 120350, 120580),
]
# Mirror: a clean falling sequence ending in a strong bear breakdown -> SHORT setup.
_SHORT_SETUP = [
    (120600, 120620, 120550, 120560),
    (120560, 120580, 120510, 120520),
    (120520, 120540, 120470, 120480),
    (120480, 120500, 120430, 120440),
    (120440, 120460, 120390, 120400),
    (120400, 120420, 120350, 120360),
    (120360, 120380, 120310, 120320),
    (120320, 120340, 120270, 120280),
    (120280, 120300, 120230, 120240),
    (120240, 120250, 120000, 120020),
]
_TREND_PULLBACK_SETUP = [
    (120000, 120080, 119980, 120060),
    (120060, 120160, 120040, 120140),
    (120140, 120260, 120120, 120240),
    (120240, 120360, 120220, 120340),
    (120340, 120900, 120320, 120440),
    (120440, 120560, 120420, 120540),
    (120540, 120620, 120320, 120380),
    (120380, 120470, 120300, 120360),
    (120360, 120500, 120340, 120460),
    (120600, 120700, 120590, 120680),
]
_FAILED_BREAKOUT_SETUP = [
    (120000, 120220, 119980, 120120),
    (120120, 120260, 120040, 120180),
    (120180, 120300, 120080, 120120),
    (120120, 120260, 120000, 120160),
    (120160, 120320, 120060, 120100),
    (120100, 120280, 119980, 120140),
    (120140, 120300, 120020, 120180),
    (120180, 120340, 120040, 120220),
    (120220, 120360, 120080, 120260),
    (120360, 120520, 119900, 119940),
]


def _ctx(**kwargs: object) -> MarketContext:
    return MarketContext(symbol="WIN", timeframe="5m", **kwargs)  # type: ignore[arg-type]


def test_checklist_waits_when_no_clear_setup() -> None:
    config = load_app_config(Path("configs/win_5m.yaml"))
    frame = load_ohlcv_csv(Path("data/sample/win_5m_sample.csv")).head(8)
    checklist = PriceActionChecklist(config.risk, config.strategy)

    result = checklist.evaluate(frame)

    assert result.status.value == "WAIT"
    assert result.direction.value == "NONE"
    assert result.setup_type.value == "NONE"
    assert result.doctrine_setup_type == "NO_TRADE"
    assert result.doctrine_compliance is True
    assert result.reasons


def test_checklist_can_return_valid_long_for_clear_trend_setup() -> None:
    result = _checklist().evaluate(_frame(_LONG_SETUP))

    assert result.direction == SignalDirection.LONG
    assert result.status == DecisionStatus.VALID
    assert result.doctrine_setup_type == "BREAKOUT_WITH_FOLLOW_THROUGH"
    assert result.doctrine_compliance is True
    assert result.score >= 70


def test_checklist_outputs_no_trade_for_wait() -> None:
    doji = [(120000, 120010, 119990, 120000)] * 8
    result = _checklist().evaluate(_frame(doji))

    assert result.status == DecisionStatus.WAIT
    assert result.setup_type == SetupType.NONE
    assert result.doctrine_setup_type == "NO_TRADE"
    assert result.doctrine_compliance is True
    assert result.doctrine_violations == []


def test_checklist_outputs_trend_pullback_for_clear_trend_pullback() -> None:
    result = _checklist().evaluate(
        _frame(_TREND_PULLBACK_SETUP),
        context=_ctx(session_behavior=SessionBehavior.TREND_UP),
    )

    assert result.status == DecisionStatus.VALID
    assert result.setup_type == SetupType.PULLBACK
    assert result.doctrine_setup_type == "TREND_PULLBACK"
    assert result.doctrine_compliance is True


def test_checklist_does_not_emit_second_entry_without_detection() -> None:
    result = _checklist().evaluate(_frame(_LONG_SETUP))

    assert result.doctrine_setup_type != "SECOND_ENTRY"


def test_checklist_outputs_failed_breakout_for_rejection() -> None:
    result = _checklist().evaluate(_frame(_FAILED_BREAKOUT_SETUP))

    assert result.status == DecisionStatus.VALID
    assert result.direction == SignalDirection.SHORT
    assert result.setup_type == SetupType.FAILED_BREAKOUT
    assert result.doctrine_setup_type == "FAILED_BREAKOUT"
    assert result.doctrine_compliance is True


def test_checklist_outputs_breakout_with_follow_through_for_clear_breakout() -> None:
    result = _checklist().evaluate(_frame(_LONG_SETUP))

    assert result.status == DecisionStatus.VALID
    assert result.setup_type == SetupType.BREAKOUT
    assert result.doctrine_setup_type == "BREAKOUT_WITH_FOLLOW_THROUGH"


def test_checklist_blocks_forbidden_setup(monkeypatch) -> None:
    def forbidden_setup(*args: object, **kwargs: object) -> str:
        return "MAGIC_PATTERN"

    monkeypatch.setattr(PriceActionChecklist, "_native_doctrine_setup_type", forbidden_setup)

    result = _checklist().evaluate(_frame(_LONG_SETUP))

    assert result.status != DecisionStatus.VALID
    assert result.doctrine_compliance is False
    assert "setup type is outside the doctrine" in result.doctrine_violations


def test_middle_of_range_penalizes_score() -> None:
    frame = _frame(_LONG_SETUP)
    checklist = _checklist()
    baseline = checklist.evaluate(frame).score

    nudged = checklist.evaluate(frame, context=_ctx(is_middle_of_range=True))

    assert nudged.score < baseline
    assert any("middle of the day range" in reason for reason in nudged.reasons)


def test_chop_penalizes_score() -> None:
    frame = _frame(_LONG_SETUP)
    checklist = _checklist()
    baseline = checklist.evaluate(frame).score

    nudged = checklist.evaluate(frame, context=_ctx(session_behavior=SessionBehavior.CHOP))

    assert nudged.score < baseline
    assert any("choppy" in reason for reason in nudged.reasons)


def test_trend_alignment_favors_same_side() -> None:
    checklist = _checklist()
    long_frame = _frame(_LONG_SETUP)
    short_frame = _frame(_SHORT_SETUP)
    up = _ctx(session_behavior=SessionBehavior.TREND_UP)

    long_base = checklist.evaluate(long_frame).score
    long_aligned = checklist.evaluate(long_frame, context=up)
    short_base = checklist.evaluate(short_frame).score
    short_against = checklist.evaluate(short_frame, context=up)

    # TREND_UP favors LONG ...
    assert long_aligned.score >= long_base
    assert any("aligned with an up session" in reason for reason in long_aligned.reasons)
    # ... and penalizes SHORT against the session.
    assert short_against.score < short_base
    assert any("short against an up session" in reason for reason in short_against.reasons)


def test_unknown_low_score_waits() -> None:
    doji = [(120000, 120010, 119990, 120000)] * 8
    result = _checklist().evaluate(
        _frame(doji), context=_ctx(session_behavior=SessionBehavior.UNKNOWN)
    )

    assert result.status == DecisionStatus.WAIT
    assert result.direction == SignalDirection.NONE
    assert result.score < 70

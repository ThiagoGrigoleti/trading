from market_copilot.strategy_doctrine.compliance import (
    check_decision_compliance,
    check_setup_allowed,
)


def test_unknown_setup_is_not_allowed() -> None:
    assert check_setup_allowed("MAGIC_PATTERN") is False


def test_compliant_decision_passes() -> None:
    result = check_decision_compliance(
        {
            "status": "VALID",
            "setup_type": "TREND_PULLBACK",
            "reasons": [
                "trend pullback aligned with market context",
                "signal candle supports the trend",
            ],
        }
    )

    assert result.compliant is True
    assert result.setup_allowed is True
    assert result.violations == []
    assert result.forbidden_terms_found == []


def test_decision_with_forbidden_reason_fails() -> None:
    result = check_decision_compliance(
        {
            "status": "WAIT",
            "setup_type": "NO_TRADE",
            "reasons": ["ICT order block with fair value gap"],
        }
    )

    assert result.compliant is False
    assert "forbidden terms found" in result.violations
    assert {"ICT", "order block", "fair value gap"}.issubset(result.forbidden_terms_found)


def test_decision_with_unknown_setup_fails() -> None:
    result = check_decision_compliance(
        {
            "status": "VALID",
            "setup_type": "PULLBACK",
            "reasons": ["trend pullback"],
        }
    )

    assert result.compliant is False
    assert result.setup_allowed is False
    assert "setup type is outside the doctrine" in result.violations

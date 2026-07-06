from market_copilot.strategy_doctrine.compliance import check_forbidden_terms


def test_forbidden_terms_detects_ict_terms() -> None:
    found = check_forbidden_terms(
        "This trade uses ICT smart money concepts, an order block and a fair value gap."
    )

    assert {"ICT", "Smart Money Concepts", "order block", "fair value gap"}.issubset(found)


def test_forbidden_terms_ignores_allowed_price_action_terms() -> None:
    found = check_forbidden_terms(
        "trend pullback near previous day high with signal candle and follow-through"
    )

    assert found == []

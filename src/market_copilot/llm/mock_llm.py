from market_copilot.core.enums import DecisionStatus, SetupType, SignalDirection
from market_copilot.llm.schemas import LLMEvaluation


def evaluate_with_mock_llm(_: str) -> LLMEvaluation:
    return LLMEvaluation(
        status=DecisionStatus.WAIT,
        direction=SignalDirection.NONE,
        setup_type=SetupType.NONE,
        confidence=35,
        reasons=["Mock evaluator defaults to no trade until real evaluation is added"],
    )

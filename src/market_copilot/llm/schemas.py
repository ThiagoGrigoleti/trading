from pydantic import BaseModel, Field

from market_copilot.core.enums import DecisionStatus, SetupType, SignalDirection


class LLMEvaluation(BaseModel):
    status: DecisionStatus
    direction: SignalDirection = SignalDirection.NONE
    setup_type: SetupType = SetupType.NONE
    confidence: int = Field(ge=0, le=100)
    reasons: list[str]

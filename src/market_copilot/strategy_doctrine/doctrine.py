from __future__ import annotations

from dataclasses import dataclass, field

from market_copilot.strategy_doctrine.vocabulary import ALLOWED_SETUP_TYPES


@dataclass(frozen=True)
class DoctrineRule:
    id: str
    title: str
    description: str
    severity: str
    applies_to: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SetupDefinition:
    setup_type: str
    required_context: list[str] = field(default_factory=list)
    required_conditions: list[str] = field(default_factory=list)
    invalidation_rules: list[str] = field(default_factory=list)
    wait_conditions: list[str] = field(default_factory=list)


def get_setup_definitions() -> list[SetupDefinition]:
    return [
        SetupDefinition(
            setup_type="TREND_PULLBACK",
            required_context=["TREND_UP or TREND_DOWN"],
            required_conditions=[
                "pullback against the trend",
                "signal candle in the trend direction",
                "not in the middle of the range",
                "technical stop and minimum risk/reward fit",
            ],
            invalidation_rules=[
                "regime is range or chop",
                "signal candle fails",
                "risk/reward is below minimum",
            ],
            wait_conditions=[
                "pullback is incomplete",
                "entry would chase price",
                "location is unclear",
            ],
        ),
        SetupDefinition(
            setup_type="SECOND_ENTRY",
            required_context=["trend or clean range extreme"],
            required_conditions=[
                "first pullback or signal attempt failed",
                "second attempt appears at an acceptable location",
                "market is not chop",
            ],
            invalidation_rules=["chop", "late entry", "no clear prior failed attempt"],
            wait_conditions=["sequence is ambiguous", "risk is too wide"],
        ),
        SetupDefinition(
            setup_type="BREAKOUT_WITH_FOLLOW_THROUGH",
            required_context=["clear level and directional pressure"],
            required_conditions=[
                "convincing close beyond the level",
                "follow-through or strong directional pressure",
                "room to target remains",
            ],
            invalidation_rules=["mere touch of level", "immediate failure back inside"],
            wait_conditions=["follow-through has not appeared", "breakout is extended"],
        ),
        SetupDefinition(
            setup_type="BREAKOUT_PULLBACK",
            required_context=["accepted breakout beyond a clear level"],
            required_conditions=[
                "breakout already occurred",
                "pullback tests the breakout area",
                "signal candle confirms continuation",
            ],
            invalidation_rules=["pullback fully negates breakout", "no continuation signal"],
            wait_conditions=["test is still developing", "location is no longer favorable"],
        ),
        SetupDefinition(
            setup_type="FAILED_BREAKOUT",
            required_context=["clear range or session level"],
            required_conditions=[
                "price breaks a relevant level",
                "breakout fails to sustain",
                "price closes back inside the prior area",
            ],
            invalidation_rules=["strong trend continues through the level"],
            wait_conditions=["failure is not confirmed", "signal candle is weak"],
        ),
        SetupDefinition(
            setup_type="REVERSAL_AFTER_CLIMAX",
            required_context=["stretched move into a level or away from VWAP"],
            required_conditions=[
                "climactic extension",
                "rejection candle",
                "confirmation is present or nearby",
            ],
            invalidation_rules=["trend pressure remains strong", "reversal lacks confirmation"],
            wait_conditions=["extension is not extreme", "risk is too wide"],
        ),
        SetupDefinition(
            setup_type="RANGE_EXTREME_SCALP",
            required_context=["clear trading range"],
            required_conditions=[
                "entry only at a range extreme",
                "never in the middle of the range",
                "smaller target with enough room",
            ],
            invalidation_rules=["range is too narrow", "market is chop", "middle of range"],
            wait_conditions=["range extreme is unclear", "target space is insufficient"],
        ),
        SetupDefinition(
            setup_type="NO_TRADE",
            required_context=["any unclear or out-of-playbook condition"],
            required_conditions=["trade does not belong to the playbook"],
            invalidation_rules=[],
            wait_conditions=["context is unclear", "setup incomplete", "forbidden concept appears"],
        ),
    ]


def doctrine_setup_types() -> set[str]:
    return {definition.setup_type for definition in get_setup_definitions()} | set(
        ALLOWED_SETUP_TYPES
    )

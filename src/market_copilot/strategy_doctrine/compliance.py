from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from market_copilot.strategy_doctrine.vocabulary import (
    ALLOWED_DECISION_STATUSES,
    ALLOWED_SETUP_TYPES,
    FORBIDDEN_TERMS,
)


@dataclass(frozen=True)
class DoctrineComplianceResult:
    compliant: bool
    violations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    forbidden_terms_found: list[str] = field(default_factory=list)
    setup_allowed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def check_forbidden_terms(text: str) -> list[str]:
    found: list[str] = []
    for term in FORBIDDEN_TERMS:
        if _contains_term(text, term):
            found.append(term)
    return found


def check_setup_allowed(setup_type: str) -> bool:
    return setup_type in set(ALLOWED_SETUP_TYPES)


def check_decision_compliance(decision: dict[str, Any] | object) -> DoctrineComplianceResult:
    setup_type = _decision_value(decision, "setup_type")
    status = _decision_value(decision, "status")
    reasons = _decision_value(decision, "reasons")

    setup_allowed = check_setup_allowed(str(setup_type))
    forbidden_terms_found = check_forbidden_terms(_decision_text(setup_type, status, reasons))
    violations: list[str] = []
    warnings: list[str] = []

    if str(status) not in ALLOWED_DECISION_STATUSES:
        violations.append("decision status is outside the doctrine")
    if not setup_allowed:
        violations.append("setup type is outside the doctrine")
    if forbidden_terms_found:
        violations.append("forbidden terms found")
    if str(status) == "VALID" and str(setup_type) == "NO_TRADE":
        violations.append("VALID decision cannot use NO_TRADE")
    if str(status) == "WAIT":
        warnings.append("WAIT is a valid conservative outcome")

    return DoctrineComplianceResult(
        compliant=not violations,
        violations=violations,
        warnings=warnings,
        forbidden_terms_found=forbidden_terms_found,
        setup_allowed=setup_allowed,
    )


def _contains_term(text: str, term: str) -> bool:
    flags = re.IGNORECASE
    if term.isupper() and " " not in term:
        pattern = rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])"
    else:
        pattern = re.escape(term)
    return re.search(pattern, text, flags) is not None


def _decision_value(decision: dict[str, Any] | object, key: str) -> Any:
    if isinstance(decision, dict):
        return decision.get(key)
    return getattr(decision, key, None)


def _decision_text(*values: Any) -> str:
    return " ".join(json.dumps(value, ensure_ascii=False, default=str) for value in values)

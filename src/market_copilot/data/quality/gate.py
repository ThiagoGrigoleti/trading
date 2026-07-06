from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from market_copilot.data.quality.report import DataQualityReport


class QualityGateStatus(StrEnum):
    APPROVED = "APPROVED"
    WARNING = "WARNING"
    BLOCKED = "BLOCKED"


@dataclass(frozen=True)
class DataQualityGatePolicy:
    min_score_ok: int = 90
    min_score_warn: int = 70
    block_on_errors: bool = True
    block_on_invalid_ohlc: bool = True
    block_on_duplicate_timestamps: bool = True
    block_on_missing_required_columns: bool = True


@dataclass(frozen=True)
class QualityGateResult:
    status: QualityGateStatus
    score: int
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    can_run: bool = False
    requires_override: bool = True


class DataQualityGate:
    def __init__(self, policy: DataQualityGatePolicy | None = None) -> None:
        self.policy = policy or DataQualityGatePolicy()

    def evaluate(self, report: DataQualityReport) -> QualityGateResult:
        serious_reasons = self._serious_reasons(report)
        score_reason = self._score_reason(report.quality_score)
        reasons = serious_reasons.copy()
        if score_reason:
            reasons.append(score_reason)

        if serious_reasons or report.quality_score < self.policy.min_score_warn:
            status = QualityGateStatus.BLOCKED
        elif report.quality_score < self.policy.min_score_ok:
            status = QualityGateStatus.WARNING
        else:
            status = QualityGateStatus.APPROVED

        return QualityGateResult(
            status=status,
            score=report.quality_score,
            reasons=reasons,
            warnings=list(report.warnings),
            errors=list(report.errors),
            can_run=status == QualityGateStatus.APPROVED,
            requires_override=status != QualityGateStatus.APPROVED,
        )

    def _serious_reasons(self, report: DataQualityReport) -> list[str]:
        reasons: list[str] = []
        if self.policy.block_on_missing_required_columns and not report.required_columns_ok:
            reasons.append("Missing required columns")
        if self.policy.block_on_duplicate_timestamps and report.duplicate_timestamps_count:
            reasons.append(
                f"Duplicate timestamps detected: {report.duplicate_timestamps_count}"
            )
        if self.policy.block_on_invalid_ohlc and report.invalid_ohlc_count:
            reasons.append(f"Invalid OHLC candles detected: {report.invalid_ohlc_count}")
        if self.policy.block_on_errors:
            reasons.extend(report.errors)
        return _deduplicate(reasons)

    def _score_reason(self, score: int) -> str | None:
        if score < self.policy.min_score_warn:
            return (
                f"Quality score {score} below warning threshold "
                f"{self.policy.min_score_warn}"
            )
        if score < self.policy.min_score_ok:
            return (
                f"Quality score {score} below approved threshold "
                f"{self.policy.min_score_ok}"
            )
        return None


def _deduplicate(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result

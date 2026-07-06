from market_copilot.data.quality.gate import (
    DataQualityGate,
    QualityGateStatus,
)
from market_copilot.data.quality.report import DataQualityReport


def test_gate_approves_high_score_without_serious_errors() -> None:
    result = DataQualityGate().evaluate(_quality_report(quality_score=95))

    assert result.status == QualityGateStatus.APPROVED
    assert result.can_run is True
    assert result.requires_override is False


def test_gate_warns_for_intermediate_score() -> None:
    result = DataQualityGate().evaluate(
        _quality_report(quality_score=80, warnings=["Zero volume candles detected: 10"])
    )

    assert result.status == QualityGateStatus.WARNING
    assert result.can_run is False
    assert result.requires_override is True
    assert "below approved threshold" in result.reasons[0]


def test_gate_blocks_low_score() -> None:
    result = DataQualityGate().evaluate(_quality_report(quality_score=60))

    assert result.status == QualityGateStatus.BLOCKED
    assert result.can_run is False
    assert result.requires_override is True
    assert "below warning threshold" in result.reasons[0]


def test_gate_blocks_serious_errors_even_with_high_score() -> None:
    result = DataQualityGate().evaluate(
        _quality_report(
            quality_score=100,
            duplicate_timestamps_count=1,
            errors=["Duplicate timestamps detected: 1"],
        )
    )

    assert result.status == QualityGateStatus.BLOCKED
    assert result.can_run is False
    assert "Duplicate timestamps detected" in " ".join(result.reasons)


def _quality_report(
    *,
    quality_score: int,
    required_columns_ok: bool = True,
    duplicate_timestamps_count: int = 0,
    invalid_ohlc_count: int = 0,
    warnings: list[str] | None = None,
    errors: list[str] | None = None,
) -> DataQualityReport:
    return DataQualityReport(
        required_columns_ok=required_columns_ok,
        row_count=10,
        first_timestamp="2026-07-01T09:00:00-03:00",
        last_timestamp="2026-07-01T09:45:00-03:00",
        timezone_detected="America/Sao_Paulo",
        duplicate_timestamps_count=duplicate_timestamps_count,
        invalid_ohlc_count=invalid_ohlc_count,
        negative_ohlc_count=0,
        missing_values_count=0,
        zero_volume_count=0,
        out_of_session_count=0,
        gaps_count=0,
        largest_gap_minutes=0.0,
        suspicious_timezone=False,
        expected_timeframe="5m",
        inferred_timeframe="5m",
        warnings=warnings or [],
        errors=errors or [],
        quality_score=quality_score,
    )

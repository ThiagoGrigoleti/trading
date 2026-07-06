from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from market_copilot.data.importers.base import INTERNAL_COLUMNS
from market_copilot.data.quality.gaps import detect_gaps, detect_timeframe
from market_copilot.data.quality.report import DataQualityReport
from market_copilot.data.quality.timezone import detect_suspicious_timezone, detect_timezone


def audit_ohlcv(
    frame: pd.DataFrame,
    *,
    expected_timeframe: str | None = None,
    session_start: str = "09:00",
    session_end: str = "18:00",
    timezone: str = "America/Sao_Paulo",
) -> DataQualityReport:
    working = frame.copy()
    errors: list[str] = []
    warnings: list[str] = []

    missing_columns = [column for column in INTERNAL_COLUMNS if column not in working.columns]
    required_columns_ok = not missing_columns
    if missing_columns:
        errors.append(f"Missing required columns: {', '.join(missing_columns)}")
        return _build_report(
            working,
            required_columns_ok=False,
            expected_timeframe=expected_timeframe,
            timezone=timezone,
            warnings=warnings,
            errors=errors,
            quality_score=0,
        )

    working["timestamp"] = pd.to_datetime(working["timestamp"], errors="coerce")
    numeric = working[["open", "high", "low", "close", "volume"]].apply(
        pd.to_numeric, errors="coerce"
    )
    working[["open", "high", "low", "close", "volume"]] = numeric

    duplicate_count = int(working["timestamp"].duplicated().sum())
    invalid_ohlc_count = int(
        (
            (working["high"] < working[["open", "close"]].max(axis=1))
            | (working["low"] > working[["open", "close"]].min(axis=1))
        ).sum()
    )
    negative_ohlc_count = int((working[["open", "high", "low", "close"]] < 0).sum().sum())
    missing_values_count = int(working[INTERNAL_COLUMNS].isna().sum().sum())
    zero_volume_count = int((working["volume"].fillna(0) == 0).sum())
    out_of_session_count = detect_out_of_session(working, session_start, session_end, timezone)
    gaps = detect_gaps(working, expected_timeframe)
    suspicious_timezone = detect_suspicious_timezone(working, timezone)
    inferred_timeframe = detect_timeframe(working)
    future_count = _future_candle_count(working, timezone)

    if duplicate_count:
        errors.append(f"Duplicate timestamps detected: {duplicate_count}")
    if invalid_ohlc_count:
        errors.append(f"Invalid OHLC candles detected: {invalid_ohlc_count}")
    if negative_ohlc_count:
        errors.append(f"Negative OHLC values detected: {negative_ohlc_count}")
    if missing_values_count:
        errors.append(f"Missing values detected: {missing_values_count}")
    if future_count:
        errors.append(f"Future candles detected: {future_count}")
    if zero_volume_count:
        warnings.append(f"Zero volume candles detected: {zero_volume_count}")
    if out_of_session_count:
        warnings.append(f"Out-of-session candles detected: {out_of_session_count}")
    if gaps:
        warnings.append(f"Intraday gaps detected: {len(gaps)}")
    if suspicious_timezone:
        warnings.append("Timestamp timezone is missing or differs from expected timezone")
    if expected_timeframe and inferred_timeframe and expected_timeframe != inferred_timeframe:
        warnings.append(
            f"Expected timeframe {expected_timeframe}, inferred {inferred_timeframe}"
        )

    score = _quality_score(
        duplicate_count=duplicate_count,
        invalid_ohlc_count=invalid_ohlc_count,
        negative_ohlc_count=negative_ohlc_count,
        missing_values_count=missing_values_count,
        future_count=future_count,
        zero_volume_count=zero_volume_count,
        out_of_session_count=out_of_session_count,
        gaps_count=len(gaps),
        suspicious_timezone=suspicious_timezone,
    )
    return _build_report(
        working,
        required_columns_ok=required_columns_ok,
        expected_timeframe=expected_timeframe,
        inferred_timeframe=inferred_timeframe,
        timezone=timezone,
        duplicate_timestamps_count=duplicate_count,
        invalid_ohlc_count=invalid_ohlc_count,
        negative_ohlc_count=negative_ohlc_count,
        missing_values_count=missing_values_count,
        zero_volume_count=zero_volume_count,
        out_of_session_count=out_of_session_count,
        gaps_count=len(gaps),
        largest_gap_minutes=max(gaps) if gaps else 0.0,
        suspicious_timezone=suspicious_timezone,
        warnings=warnings,
        errors=errors,
        quality_score=score,
    )


def detect_out_of_session(
    frame: pd.DataFrame, session_start: str, session_end: str, timezone: str
) -> int:
    if frame.empty or "timestamp" not in frame:
        return 0
    zone = ZoneInfo(timezone)
    start_time = datetime.strptime(session_start, "%H:%M").time()
    end_time = datetime.strptime(session_end, "%H:%M").time()
    count = 0
    for value in pd.to_datetime(frame["timestamp"], errors="coerce").dropna():
        timestamp = pd.Timestamp(value)
        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize(zone)
        else:
            timestamp = timestamp.tz_convert(zone)
        if not (start_time <= timestamp.time() <= end_time):
            count += 1
    return count


def _future_candle_count(frame: pd.DataFrame, timezone: str) -> int:
    if frame.empty:
        return 0
    zone = ZoneInfo(timezone)
    now = pd.Timestamp.now(tz=zone)
    count = 0
    for value in pd.to_datetime(frame["timestamp"], errors="coerce").dropna():
        timestamp = pd.Timestamp(value)
        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize(zone)
        else:
            timestamp = timestamp.tz_convert(zone)
        if timestamp > now:
            count += 1
    return count


def _quality_score(
    *,
    duplicate_count: int,
    invalid_ohlc_count: int,
    negative_ohlc_count: int,
    missing_values_count: int,
    future_count: int,
    zero_volume_count: int,
    out_of_session_count: int,
    gaps_count: int,
    suspicious_timezone: bool,
) -> int:
    score = 100
    score -= duplicate_count * 10
    score -= invalid_ohlc_count * 20
    score -= negative_ohlc_count * 20
    score -= missing_values_count * 15
    score -= future_count * 30
    score -= zero_volume_count * 2
    score -= out_of_session_count * 3
    score -= gaps_count * 5
    if suspicious_timezone:
        score -= 5
    return max(score, 0)


def _build_report(
    frame: pd.DataFrame,
    *,
    required_columns_ok: bool,
    expected_timeframe: str | None,
    timezone: str,
    warnings: list[str],
    errors: list[str],
    quality_score: int,
    inferred_timeframe: str | None = None,
    duplicate_timestamps_count: int = 0,
    invalid_ohlc_count: int = 0,
    negative_ohlc_count: int = 0,
    missing_values_count: int = 0,
    zero_volume_count: int = 0,
    out_of_session_count: int = 0,
    gaps_count: int = 0,
    largest_gap_minutes: float = 0.0,
    suspicious_timezone: bool = False,
) -> DataQualityReport:
    timestamps = (
        pd.to_datetime(frame["timestamp"], errors="coerce")
        if "timestamp" in frame
        else pd.Series([])
    )
    valid_timestamps = timestamps.dropna()
    first_timestamp = (
        _timestamp_to_string(valid_timestamps.min()) if len(valid_timestamps) else None
    )
    last_timestamp = (
        _timestamp_to_string(valid_timestamps.max()) if len(valid_timestamps) else None
    )
    return DataQualityReport(
        required_columns_ok=required_columns_ok,
        row_count=len(frame),
        first_timestamp=first_timestamp,
        last_timestamp=last_timestamp,
        timezone_detected=detect_timezone(frame),
        duplicate_timestamps_count=duplicate_timestamps_count,
        invalid_ohlc_count=invalid_ohlc_count,
        negative_ohlc_count=negative_ohlc_count,
        missing_values_count=missing_values_count,
        zero_volume_count=zero_volume_count,
        out_of_session_count=out_of_session_count,
        gaps_count=gaps_count,
        largest_gap_minutes=round(float(largest_gap_minutes), 2),
        suspicious_timezone=suspicious_timezone,
        expected_timeframe=expected_timeframe,
        inferred_timeframe=inferred_timeframe or detect_timeframe(frame),
        warnings=warnings,
        errors=errors,
        quality_score=quality_score,
    )


def _timestamp_to_string(value: object) -> str:
    return str(pd.Timestamp(value).isoformat())

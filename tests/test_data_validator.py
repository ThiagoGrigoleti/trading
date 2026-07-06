from pathlib import Path

import pytest

from market_copilot.data.validators import DataValidationError, validate_ohlcv_csv


def test_valid_sample_csv_passes_validation() -> None:
    report = validate_ohlcv_csv(Path("data/sample/win_5m_sample.csv"))

    assert report.is_valid is True
    assert report.rows > 0
    assert report.errors == []


def test_rejects_high_below_open_or_close(tmp_path: Path) -> None:
    csv_path = tmp_path / "bad.csv"
    csv_path.write_text(
        "timestamp,open,high,low,close,volume\n"
        "2026-07-01T09:00:00-03:00,100,101,99,102,1000\n",
        encoding="utf-8",
    )

    with pytest.raises(DataValidationError, match="high must be"):
        validate_ohlcv_csv(csv_path, raise_on_error=True)

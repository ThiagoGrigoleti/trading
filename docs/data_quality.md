# Data Quality

The data quality report checks whether a dataset is suitable for replay or backtest.

## Checks

- Required columns: `timestamp,open,high,low,close,volume`
- Row count and first/last timestamp
- Detected timezone and suspicious timezone flag
- Duplicate timestamps
- Invalid candles where `high < max(open, close)` or `low > min(open, close)`
- Negative OHLC values
- Missing values
- Zero volume candles
- Candles outside the configured session
- Intraday gaps larger than the expected timeframe
- Expected vs inferred timeframe

## Quality Score

The score starts at 100. Errors such as invalid OHLC, duplicated timestamps, missing values, negative prices, and future candles subtract more. Warnings such as zero volume, gaps, suspicious timezone, and out-of-session bars subtract less.

Backtests over low-quality data are blocked by default. Warning-level data is
allowed only with an explicit override, because replay/backtest metrics are only
as reliable as the candles behind them.

## Gate

Replay and backtest apply `DataQualityGate` before loading the strategy loop:

- `APPROVED`: score is at least the configured OK threshold and no serious errors exist.
- `WARNING`: score is below OK but at least the warning threshold.
- `BLOCKED`: score is below warning, or serious errors such as duplicate timestamps, invalid OHLC, missing required columns, or audit errors were found.

Use `--allow-low-quality` to continue with `WARNING` data. Use `--force` only for
an explicit override; the run summary and HTML report record that override.

## CLI

```bash
market-copilot audit-data --input data/imported/win_5m_profit.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo --output reports/data_quality/win_5m_quality.json
market-copilot replay --dataset <dataset_id> --output reports/runs
market-copilot backtest --dataset <dataset_id>
```

See `docs/data_quality_gate.md` for the full policy and catalog workflow.

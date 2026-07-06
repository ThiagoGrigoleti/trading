# Data Contract

The initial data source is a CSV file with OHLCV candles.

Required columns:

```text
timestamp,open,high,low,close,volume
```

Rules:

- `timestamp` must be parseable as ISO 8601.
- `open`, `high`, `low`, and `close` must be numeric and non-negative.
- `volume` must be numeric and non-negative.
- `high` must be greater than or equal to both `open` and `close`.
- `low` must be less than or equal to both `open` and `close`.
- Timestamps must be strictly increasing.
- Duplicate timestamps are rejected.

The loader returns a pandas DataFrame sorted by timestamp. Replay and backtest functions consume candles in order and must not use future rows while making a current decision.

## Decision Journal Contract

Replay writes one decision per visible candle. Each decision contains:

- `timestamp`, `symbol`, `timeframe`
- current candle `open`, `high`, `low`, `close`, `volume`
- `market_regime` and `preferred_direction`
- `status`, `direction`, `setup_type`, `score`, and `reasons`
- `detected_levels`
- `risk_flags` and `trade_allowed`
- `candle_number` and `candles_available`

`candle_number` and `candles_available` are one-based and must match the number of candles visible to replay at that decision point.

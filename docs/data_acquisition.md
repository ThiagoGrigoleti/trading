# Data Acquisition

This phase focuses on getting trustworthy OHLCV data into the internal contract before improving any strategy logic.

## Sources

- Manual CSV export is the primary path for real WIN data at the start. Profit/Neologica, MT5, TradingView, and some brokers can export intraday candles.
- `yfinance` is useful for prototyping the pipeline with assets such as `^BVSP`, `PETR4.SA`, `VALE3.SA`, and `SPY`, but it is not a professional WIN market-data source.
- MT5 depends on a local terminal that is installed, open, logged in, and able to see the requested symbol.
- Optional external profiles can fetch/list Kaggle candidates or import local
  HistData-style files without making those tools required dependencies. See
  [external_datasets.md](external_datasets.md).
- Professional B3 intraday data usually comes through vendors, distributors, broker feeds, or paid market-data products, not through a simple free CSV endpoint.

## Why Quality First

Bad data can make any strategy look better or worse than it is. Missing candles, duplicated timestamps, invalid OHLC values, timezone mistakes, and out-of-session bars can all pollute replay and backtests. The system now imports, normalizes, audits, stores metadata, and catalogs datasets before they are used downstream.

## Import Example

```bash
market-copilot import-data --input data/sample/formats/profit_like_win_5m.csv --output data/imported/win_5m_profit.csv --format profit --symbol WIN --timeframe 5m --timezone America/Sao_Paulo
```

## External Dataset Examples

```bash
market-copilot external list-profiles
market-copilot external import-histdata --input data/sample/formats/histdata_1m_sample.csv --output data/imported/histdata_5m_sample.csv --symbol EURUSD --source-timezone America/New_York --target-timezone America/Sao_Paulo --resample 5m
market-copilot validate-data data/imported/histdata_5m_sample.csv
```

Kaggle support is optional:

```bash
python -m pip install -e ".[kaggle]"
market-copilot external fetch --profile kaggle_win_mini_index --output-dir data/external/raw
```

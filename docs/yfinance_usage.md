# yfinance Usage

`yfinance` is optional and intended for pipeline prototyping and research convenience. It is not a professional source for WIN intraday data.

## Install

```bash
python -m pip install -e ".[data]"
```

## Examples

```bash
market-copilot fetch-data --source yfinance --symbol ^BVSP --timeframe 5m --start 2026-06-01 --end 2026-07-01 --output data/imported/bvsp_5m.csv --timezone America/Sao_Paulo
market-copilot fetch-data --source yfinance --symbol PETR4.SA --timeframe 5m --start 2026-06-01 --end 2026-07-01 --output data/imported/petr4_5m.csv --timezone America/Sao_Paulo
market-copilot fetch-data --source yfinance --symbol VALE3.SA --timeframe 5m --start 2026-06-01 --end 2026-07-01 --output data/imported/vale3_5m.csv --timezone America/Sao_Paulo
market-copilot fetch-data --source yfinance --symbol SPY --timeframe 5m --start 2026-06-01 --end 2026-07-01 --output data/imported/spy_5m.csv --timezone America/Sao_Paulo
```

Intraday history windows can be limited by Yahoo Finance. Empty responses, adjusted columns, and timezone differences should be expected and audited.

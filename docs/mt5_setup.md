# MT5 Setup

MT5 support is optional and does not perform login or order execution.

## Install

```bash
python -m pip install -e ".[mt5]"
```

## Requirements

- Install and open the MetaTrader 5 terminal.
- Log in manually through the terminal.
- Make the desired symbol visible in Market Watch.
- Increase the terminal's available history if needed.
- The MT5 Python API returns timestamps in UTC; `market-copilot` converts them to the requested timezone.

WIN symbols vary by broker and contract expiration. Examples include `WINQ26`, `WINV26`, `WIN$N`, and `WIN@`.

## Example

```bash
market-copilot fetch-data --source mt5 --symbol WINQ26 --timeframe 5m --start 2026-06-01 --end 2026-07-01 --output data/imported/win_5m.csv --timezone America/Sao_Paulo
```

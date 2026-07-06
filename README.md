# market-copilot

`market-copilot` is the first organized version of a Python repo for a day-trading copilot focused on mini index / index futures. It is built for OHLCV data validation, candle replay, simple backtests, risk discipline, an auditable trade journal, and a deterministic price-action checklist.

The project starts with WIN-style 5-minute candles, but the package boundaries leave room for mini dollar, forex, crypto, MT5 read-only adapters, richer reports, and future model comparisons.

## What This Is Not

- It is not an autonomous trading robot.
- It does not connect to a broker.
- It does not place real orders.
- It does not call OpenAI, Anthropic, Gemini, DeepSeek, Grok, or any other real LLM.
- It does not promise profit or trading performance.

This repo is educational software for replay, research, logging, and operational discipline.

## Install

Using `uv`:

```bash
uv sync --extra dev
```

Using `pip`:

```bash
python -m pip install -e ".[dev]"
```

## Run Tests

```bash
pytest
```

Optional quality checks:

```bash
ruff check .
mypy src
```

Optional market-data extras:

```bash
python -m pip install -e ".[data]"  # yfinance prototyping
python -m pip install -e ".[mt5]"   # MetaTrader5 local terminal adapter
python -m pip install -e ".[kaggle]"  # optional Kaggle dataset fetch
```

## CLI Examples

All commands work through either the module entry point:

```bash
python -m market_copilot.cli doctor
python -m market_copilot.cli validate-data data/sample/win_5m_sample.csv
python -m market_copilot.cli replay --config configs/win_5m.yaml --output reports/runs
python -m market_copilot.cli backtest --config configs/win_5m.yaml
```

Or, after installation, the console script:

```bash
market-copilot doctor
market-copilot validate-data data/sample/win_5m_sample.csv
market-copilot replay --config configs/win_5m.yaml --output reports/runs
market-copilot replay --config configs/win_5m.yaml --date 2026-07-01 --output reports/runs
market-copilot backtest --config configs/win_5m.yaml
market-copilot report --run reports/runs/<run_id>
```

`replay --date <YYYY-MM-DD>` replays a single trading day. If the date is not in
the dataset the command fails with a clear error listing the available dates.

### Multi-day sample (previous-day levels)

The default `win_5m_sample.csv` has a single session, so previous-day levels
(`previous_day_high/low/close`) are always `None` and the cross-day path is never
exercised. `data/sample/win_5m_multi_day_sample.csv` is a **synthetic compact
sample** with three sessions — `2026-06-29` (range/chop), `2026-06-30` (trend up)
and `2026-07-01` (failed breakout then trend down) — each 09:00–11:00 at 5m. Use
`configs/win_5m_multi_day.yaml` to drive it:

```bash
market-copilot validate-data data/sample/win_5m_multi_day_sample.csv
market-copilot replay --config configs/win_5m_multi_day.yaml --output reports/runs
market-copilot replay --config configs/win_5m_multi_day.yaml --date 2026-06-30 --output reports/runs
market-copilot replay --config configs/win_5m_multi_day.yaml --date 2026-07-01 --output reports/runs
market-copilot backtest --config configs/win_5m_multi_day.yaml
```

On `2026-06-30` the previous-day levels come from `2026-06-29`; on `2026-07-01`
they come from `2026-06-30`. The `summary.json` `market_context.final_levels`
block and the report's **Market Levels** / **Proximity** sections are only fully
populated once a prior completed session exists. See
[docs/session_intelligence.md](docs/session_intelligence.md).

> **Sample is a synthetic compact fixture, not evidence.** It is three 2h/day
> sessions (not the full `09:00–18:00`), built only to exercise the plumbing of
> previous-day levels, the initial balance, and the no-lookahead guarantee. It
> does **not** prove performance and has no real microstructure. It should not be
> read as evidence of operational robustness. The real next step is importing a
> Profit/MT5 CSV with multiple real sessions.

`data/sample/win_5m_multi_day_trade_sample.csv` is a separate synthetic fixture
for exercising the trade path across multiple sessions. It intentionally produces
at least one deterministic VALID decision/trade so `trades.csv`, PnL, costs and
HTML report plumbing are covered:

```bash
market-copilot validate-data data/sample/win_5m_multi_day_trade_sample.csv
market-copilot backtest --config configs/win_5m_multi_day_trade.yaml
market-copilot replay --config configs/win_5m_multi_day_trade.yaml --output reports/runs
```

It is not a performance sample and does not represent realistic fills.

### Replay and backtest are both context-aware

Both `replay` and `backtest` evaluate the checklist with the same no-lookahead
`MarketContext` (`evaluate(frame, context=...)`), so a backtest trade reflects the
same decision the copilot's replay would make. Both also enforce the Data Quality
Gate before running. The backtest still simplifies fills (entry at candle close,
fixed stop/target, short exit horizon, and candle-level fills). `slippage_points`
is an estimated cost per side, charged once on entry and once on exit. Its P&L is
a baseline, not a promise.

Data acquisition commands:

```bash
market-copilot import-data --input data/sample/formats/profit_like_win_5m.csv --output data/imported/win_5m_profit.csv --format profit --symbol WIN --timeframe 5m --timezone America/Sao_Paulo
market-copilot audit-data --input data/imported/win_5m_profit.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo --output reports/data_quality/win_5m_quality.json
market-copilot list-datasets
market-copilot show-dataset --id <dataset_id>
market-copilot replay --dataset <dataset_id> --output reports/runs
market-copilot backtest --dataset <dataset_id>
market-copilot gate-data --input data/sample/formats/generic_win_5m.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo
```

`yfinance` example after installing `.[data]`:

```bash
market-copilot fetch-data --source yfinance --symbol ^BVSP --timeframe 5m --start 2026-06-01 --end 2026-07-01 --output data/imported/bvsp_5m.csv --timezone America/Sao_Paulo
```

Optional external datasets, without making Kaggle/HistData mandatory:

```bash
market-copilot external list-profiles
market-copilot external fetch --profile kaggle_win_mini_index --output-dir data/external/raw
market-copilot external inspect --path data/external/raw/kaggle_win_mini_index
market-copilot external import-local --profile kaggle_win_mini_index --input data/external/manual/mini-index-futures-win-dataset.zip --output data/imported/win_kaggle.csv --symbol WIN --timeframe 5m --timezone America/Sao_Paulo --write-config configs/win_5m_kaggle.yaml
market-copilot external import-histdata --input data/sample/formats/histdata_1m_sample.csv --output data/imported/histdata_5m_sample.csv --symbol EURUSD --source-timezone America/New_York --target-timezone America/Sao_Paulo --resample 5m
market-copilot validate-data data/imported/histdata_5m_sample.csv
```

Kaggle requires a local `kaggle.json` token and `pip install -e ".[kaggle]"`.
External S&P/Nasdaq/FX datasets are useful pipeline proxies, not evidence about
WIN/B3 behavior. See [docs/external_datasets.md](docs/external_datasets.md).

## Replay Journal

Each replay run writes artifacts under `reports/runs/<run_id>/`:

- `decisions.jsonl`: one structured decision per candle.
- `decisions.csv`: the same decisions flattened for spreadsheets.
- `trades.csv`: written for runs that include simulated trades.
- `summary.json`: decision metrics plus trade metrics when trades exist.
- `report.html`: a static HTML report with session metrics, recent decisions, reasons, trades, and disclaimer.

Decision records include the current candle, market regime, preferred direction,
checklist status, score, reasons, detected levels, risk flags, trade permission,
candle number, and candles available at that point. They also include the native
doctrine fields: `doctrine_setup_type`, `doctrine_compliance`,
`doctrine_violations`, and `forbidden_terms_found`. Replay decisions are built
from `frame.iloc[: index + 1]`, so future candles are not visible to the
checklist or report fields.

Each record is also enriched with **no-lookahead session context**: `session_date`, `session_phase`, `session_behavior`, `range_position`, `vwap`, previous-day levels, current-day levels so far, initial balance, and `context_notes`. See [docs/session_intelligence.md](docs/session_intelligence.md) and [docs/market_context.md](docs/market_context.md).

## Data Acquisition

All imported or fetched data is normalized to:

```text
timestamp,open,high,low,close,volume
```

Supported CSV import formats:

- `generic`: internal OHLCV contract.
- `profit`: Profit/Neologica-like `Data,Hora,Abertura,Maxima,Minima,Fechamento,Volume`.
- `tradingview`: TradingView-style `time,open,high,low,close,Volume`.
- `mt5`: MT5 exported `Date,Time,Open,High,Low,Close,TickVol,Vol,Spread`.

CSV import is the recommended first path for real WIN data. `yfinance` is only for prototyping the pipeline, and MT5 requires a locally installed, open, logged-in terminal.

## Data Quality Gate

Replay and backtest audit the configured dataset before running. By default, bad
data is blocked and warning-level data requires an explicit override:

```bash
market-copilot gate-data --input data/sample/formats/generic_win_5m.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo
market-copilot gate-data --input data/sample/bad/win_5m_gap_warning.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo --allow-low-quality
market-copilot gate-data --input data/sample/bad/win_5m_invalid_ohlc.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo --force
market-copilot replay --config configs/win_5m.yaml --allow-low-quality
market-copilot backtest --config configs/win_5m.yaml --allow-low-quality
market-copilot replay --config configs/win_5m.yaml --force
```

Each catalog entry receives a stable ID like
`WIN_5m_profit_a1b2c3d4`. When a run uses `--dataset`, the CSV path and metadata
come from the catalog, and `summary.json` records `data_quality`, dataset hash,
gate status, and whether an override was used.

Sample bad datasets live in `data/sample/bad/` for manual inspection:
duplicate timestamps and invalid OHLC are `BLOCKED`; gap, zero-volume, and
out-of-session examples demonstrate warning-style data quality issues.

## Strategy Doctrine

The copilot follows a conservative price-action doctrine focused on signal
quality, not signal quantity. The core reading is inspired by structural Al
Brooks-style price action: context first, regime before setup, location before
entry, and risk before profit.

False breakout / Turtle Soup ideas are allowed only as a complementary
FAILED_BREAKOUT or REVERSAL_AFTER_CLIMAX filter. They are not a second strategy
and do not authorize fighting a strong trend without clear evidence.

The doctrine explicitly bans mixing unrelated frameworks such as ICT, Smart
Money Concepts, order blocks, fair value gaps, Wyckoff, Elliott Waves,
Fibonacci, RSI, MACD, Bollinger Bands, Volume Profile, DOM/tape reading without
tape data, and news triggers without a news pipeline.

`WAIT` is a valid positive decision. If context, setup, signal candle,
location, data quality, or risk/reward are unclear, the copilot should wait.
The checklist now emits `doctrine_setup_type` natively while preserving the older
`setup_type` field for compatibility. `SECOND_ENTRY` is still part of the
doctrine vocabulary, but the checklist does not emit it until there is robust
second-entry detection; ambiguous cases remain `WAIT` / `NO_TRADE`.
See [docs/strategy_doctrine.md](docs/strategy_doctrine.md),
[docs/setup_definitions.md](docs/setup_definitions.md),
[docs/forbidden_concepts.md](docs/forbidden_concepts.md), and
[docs/signal_quality.md](docs/signal_quality.md).

## Architecture

The first flow is deliberately small:

```text
CSV/DataFeed -> Features -> Strategy/Checklist -> RiskManager -> Decision -> Backtest/Replay -> Report
```

The modules are separated so the checklist, risk manager, backtest engine, replay player, reports, broker stubs, MT5 stubs, and future LLM evaluators can evolve independently.

## Roadmap

- Phase 0: repo, CLI, CSV data, deterministic checklist, replay, simple backtest.
- Phase 0.5: auditable replay journal, JSONL/CSV artifacts, summary metrics, static HTML report.
- Phase 1: better visual replay, richer metrics, multi-day trade journal workflow.
- Phase 2: Strategy Doctrine & Compliance, native doctrine setup emission, plus MT5 read-only adapter and more realistic trading costs.
- Phase 3: LLM offline evaluator only after doctrine compliance, without lookahead.
- Phase 4: paper trading, Telegram/Discord alerts, local dashboard.
- Phase 5: real execution only after extensive testing, feature flags, and hard risk locks.

## Disclaimer

Trading futures and leveraged products involves substantial risk. This project is for education, research, and workflow discipline only. Test everything with historical and paper data before considering any live-market use.

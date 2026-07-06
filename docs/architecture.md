# Architecture

`market-copilot` is organized as a modular research and replay system, not as a live trading robot.

```text
CSV/DataFeed -> Quality Gate -> Features -> Strategy/Checklist -> RiskManager -> Decision -> Backtest/Replay -> Report
```

## Modules

- `config`: loads YAML configuration into typed Pydantic models.
- `core`: shared models and enums such as candles, context, decisions, risk plans, and backtest results.
- `data`: CSV loading, schema validation, and future resampling utilities.
- `data.importers`: normalize external CSV formats from generic exports, Profit, TradingView, and MT5.
- `data.external`: optional dataset profiles plus Kaggle/manual ZIP/CSV/HistData helpers. These are acquisition helpers only; they do not bypass the quality gate.
- `data.sources`: fetch or load OHLCV from local CSV, yfinance, and MT5 adapters.
- `data.quality`: audit timestamps, gaps, session limits, invalid candles, quality score, and the replay/backtest quality gate.
- `data.sessions`: split OHLCV into trading days (pregões), filter session hours, and detect intraday gaps — timezone-aware and no-lookahead.
- `data.storage`: save normalized datasets, sidecar metadata, hashes, and catalog entries.
- `features`: candle, market structure, level, VWAP, and moving-average helpers, plus session VWAP, session levels, the session classifier, and the `MarketContextBuilder` that assembles the no-lookahead `MarketContext`.
- `strategies`: deterministic strategy contracts and the first price-action checklist.
- `risk`: trade lockouts, position sizing, daily loss, and trade count rules.
- `backtest`: simple loop-based engine with an adapter placeholder for `backtesting.py`.
- `replay`: candle-by-candle playback that never looks ahead and writes auditable run artifacts.
- `reports`: JSONL/CSV journal writers, session summaries, and static HTML reports.
- `adapters`: broker and MT5 stubs only; no live execution.
- `llm`: prompt and schema scaffolding with a deterministic mock.

## Design Boundary

The first version favors readable, deterministic code over cleverness. Future engines such as `backtesting.py`, vectorized research via `vectorbt`, MT5 read-only data collection, and LLM comparison can plug into the existing boundaries without changing the replay and risk contracts.

## Data Acquisition Flow

```text
External CSV / yfinance / MT5 -> Importer or Source -> Internal OHLCV -> Quality Audit -> Storage + Metadata -> Catalog
```

Data acquisition is intentionally separate from strategies. A dataset should pass quality checks before replay or backtest uses it.

## Quality Gate Flow

```text
Config or Catalog Dataset -> OHLCV Audit -> DataQualityGate -> Replay/Backtest -> Summary + HTML Report
```

The gate blocks low-quality data by default. `--allow-low-quality` permits
warning-level data, and `--force` records an explicit override for exceptional
cases. The run summary stores `data_quality`, including the gate status, reasons,
warnings, errors, dataset hash, and override flag.

## Replay Artifacts

Replay creates `reports/runs/<run_id>/` with:

- `decisions.jsonl`
- `decisions.csv`
- `summary.json`
- `report.html`
- `trades.csv` when a run includes trades

The decision flow remains no-lookahead: for candle `N`, the replay player slices the data as `frame.iloc[:N]` and derives the checklist, market regime, levels, risk fields, and the enriched `MarketContext` from that visible subset only. See [session_intelligence.md](session_intelligence.md) and [market_context.md](market_context.md).

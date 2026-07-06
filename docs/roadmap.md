# Roadmap

## Phase 0

- Repo structure, CLI, CSV data, deterministic checklist.
- Risk manager, replay, simple backtest, docs, and tests.

## Phase 0.5

- Auditable replay run folders.
- Decision journal in JSONL and CSV.
- Session summary metrics for copiloto decisions.
- Static HTML report for replay and backtest runs.
- Tests for journal, reports, artifact generation, and no-lookahead replay.

## Phase 1

- Better visual replay.
- Improved metrics.
- Multi-day trade journal workflow.
- Multiple days of sample and imported data.

## Phase 2

- Strategy Doctrine & Compliance.
- Closed setup vocabulary, forbidden concepts, and doctrine compliance metrics.
- Native `doctrine_setup_type` emission from the deterministic checklist while
  keeping legacy `setup_type` compatibility.
- WAIT as a positive conservative decision.
- MT5 read-only adapter.
- HTML report export.
- Backtest costs with round-trip commission and per-side slippage.
- Remaining cost realism still excludes real order book fills, queue position,
  partial fills, spread dynamics, and broker/exchange execution behavior.

## Phase 3

- LLM Offline Evaluator only after doctrine compliance.
- LLM evaluator compared against the checklist and doctrine contract.
- Benchmark GPT, Claude, Gemini, DeepSeek, and Grok responses.
- Evaluation harness with strict no-lookahead checks.

## Phase 4

- Paper trading.
- Telegram/Discord alerts.
- Local dashboard.

## Phase 5

- Real execution only after extensive testing.
- Feature flag, strict kill switches, and broker-specific safety review.

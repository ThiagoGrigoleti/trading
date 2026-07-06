# Replay Journal

Phase 0.5 adds auditable replay runs. A run is a folder under `reports/runs/` that contains the decisions and report artifacts needed to inspect what the copilot saw at each candle.

## Files

- `decisions.jsonl`: one JSON object per candle.
- `decisions.csv`: spreadsheet-friendly decision export.
- `trades.csv`: present when a replay/backtest run has simulated trades.
- `summary.json`: aggregate decision metrics and trade metrics when available.
- `report.html`: static HTML report with no frontend framework.

`summary.json` also includes `data_quality`, with the audited score, gate status,
gate reasons, warnings, errors, dataset metadata path/hash when available, and
whether `--allow-low-quality` or `--force` was used.

## Market Context Fields

Each decision record is enriched with no-lookahead session context:
`session_date`, `session_phase`, `session_behavior`, `range_position`, `vwap`,
`previous_day_high/low/close`, `current_day_open`, `current_day_high_so_far`,
`current_day_low_so_far`, `initial_balance_high/low`, `is_near_vwap`,
`is_middle_of_range`, and `context_notes`. `summary.json` adds distributions
(`session_phase_distribution`, `session_behavior_distribution`,
`signals_by_session_phase`, `signals_by_session_behavior`,
`dominant_session_behavior`), and `report.html` gains a Market Context section.
See [session_intelligence.md](session_intelligence.md) and
[market_context.md](market_context.md).

## Replay a Single Day

```bash
market-copilot replay --config configs/win_5m.yaml --date 2026-07-01 --output reports/runs
```

An unknown date fails with a clear error listing the available dates. Previous-day
levels still resolve because the full dataset is available for prior sessions.

## No-Lookahead Rule

Replay builds each decision from the visible slice ending at the current candle. Features such as regime and detected levels are recomputed from that slice and do not include future rows.

The quality gate runs before replay starts and does not expose future candles to
the checklist. It only decides whether the dataset is acceptable for the run.

## Regenerating HTML

```bash
market-copilot report --run reports/runs/<run_id>
```

The command reads `summary.json`, `decisions.jsonl`, and optional `trades.csv`, then rewrites `report.html`.

## Catalog Runs

```bash
market-copilot replay --dataset <dataset_id> --output reports/runs
market-copilot backtest --dataset <dataset_id>
```

Catalog runs resolve the CSV path and metadata from `data/catalog/datasets.json`
and save the dataset ID in the summary.

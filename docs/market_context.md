# Market Context

`MarketContext` (`core/models.py`) is the enriched, no-lookahead snapshot built for
each candle by `MarketContextBuilder` (`features/context_builder.py`). It feeds the
price-action checklist today and is designed to feed an LLM evaluator later.

## Fields

| Field | Meaning |
|-------|---------|
| `symbol`, `timeframe` | Instrument identity. |
| `timestamp` | Decision candle timestamp. |
| `session_date` | Local trading day (see [session_intelligence.md](session_intelligence.md)). |
| `session_phase` | `SessionPhase` bucket (OPENING, MORNING, …). |
| `session_behavior` | `SessionBehavior` classification. |
| `market_regime` / `regime` | Regime from `infer_market_regime` (legacy `regime` kept). |
| `levels` | `SessionLevels`: previous-day + current-day + IB + VWAP. |
| `market_levels` | List of `MarketLevel(kind, price, distance_points, is_near)`. |
| `range_position` | `(close - low_so_far) / (high_so_far - low_so_far)`; `0.5` if flat. |
| `is_middle_of_range` | `True` when `range_position` is within `[0.35, 0.65]`. |
| `volatility_estimate` | Mean candle range over the recent session window. |
| `candles_available` / `candles_seen` | Candles seen in the current session so far. |
| `is_near_day_high` / `is_near_day_low` | Close within threshold of the day extreme. |
| `is_near_vwap` | Close within threshold of VWAP. |
| `is_near_previous_day_high` / `is_near_previous_day_low` | Close near prior-day extreme. |
| `notes` | Behavior reasons + level notes (e.g. "Initial balance window not complete yet"). |

Proximity uses `market.level_near_threshold_points` from config. `SessionLevels`
fields are `None` when unavailable (no prior day, IB not complete) so downstream
code can distinguish "unknown" from "zero".

The IB fields are anchored to `market.session_start`. A late-starting CSV does
not move the opening window; when the official opening window is incomplete, the
fields remain `None`.

## Persisted Fields

`market_context_fields(context)` flattens the context into the columns written to
`decisions.jsonl` / `decisions.csv`: `session_date`, `session_phase`,
`session_behavior`, `range_position`, `vwap`, `previous_day_high/low/close`,
`current_day_open`, `current_day_high_so_far`, `current_day_low_so_far`,
`initial_balance_high/low`, `is_near_vwap`, `is_near_day_high`, `is_near_day_low`,
`is_near_previous_day_high`, `is_near_previous_day_low`, `is_middle_of_range`,
`context_notes`.

## Summary `market_context` Block

`summarize_decisions(...)` aggregates the per-candle fields above into a nested
`market_context` object in `summary.json` (present only for context-aware replay
runs; backtests without per-candle context omit it):

| Key | Meaning |
|-----|---------|
| `dominant_session_behavior` | Most frequent non-`UNKNOWN` behavior across the run. |
| `phase_distribution` | Count of decisions per `SessionPhase`. |
| `behavior_distribution` | Count of decisions per `SessionBehavior`. |
| `near_vwap_count` | Decisions with `is_near_vwap`. |
| `near_day_high_count` / `near_day_low_count` | Decisions near the current-day extreme so far. |
| `near_previous_day_high_count` / `near_previous_day_low_count` | Decisions near the prior-day extreme. |
| `middle_of_range_count` | Decisions with `is_middle_of_range`. |
| `final_levels` | Levels snapshot at the **last emitted** decision of the run. |

`final_levels` mirrors `SessionLevels`: `previous_day_high`, `previous_day_low`,
`previous_day_close`, `current_day_open`, `current_day_high_so_far`,
`current_day_low_so_far`, `initial_balance_high`, `initial_balance_low`, `vwap`.
Any level still unavailable at that point (e.g. IB not complete, no prior day) is
`null`. The HTML report renders the same data under its **Market Levels** and
**Proximity** sections. Multi-day data is required for the previous-day counters
and levels to be non-null — see
[session_intelligence.md](session_intelligence.md).

## How It Feeds the Checklist

`PriceActionChecklist.evaluate(frame, context=...)` applies light, non-aggressive
adjustments (see [strategy_playbook.md](strategy_playbook.md)):

- Penalize when `is_middle_of_range`.
- Penalize `CHOP` behavior (config `strategy.penalize_chop`).
- Nudge toward trend alignment (config `strategy.prefer_trend_alignment`): favor
  LONG in up-sessions / SHORT in down-sessions, penalize the opposite.

The checklist never becomes aggressive from context; when in doubt it stays `WAIT`.

Both the **replay** and the **backtest** call `evaluate(frame, context=...)` with
the same no-lookahead context, so a backtest trade reflects the same decision the
copilot's replay would make. They are aligned by construction, not two different
strategies. (The backtest still simplifies fills — see
[strategy_playbook.md](strategy_playbook.md).)

## Future: Feeding an LLM

The same structured context is a natural prompt payload for a future LLM evaluator
(Phase 3). Because every field is no-lookahead and serializable, a run's
`decisions.jsonl` can be replayed into a model exactly as the checklist saw it,
enabling apples-to-apples comparison against the deterministic baseline — still
with no lookahead and no real order execution.

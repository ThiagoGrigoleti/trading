# Strategy Playbook

This version contains only initial deterministic heuristics. It does not try to encode a full Al Brooks-style discretionary process.

The authoritative doctrine lives in [strategy_doctrine.md](strategy_doctrine.md),
[setup_definitions.md](setup_definitions.md), [forbidden_concepts.md](forbidden_concepts.md),
and [signal_quality.md](signal_quality.md). This playbook must stay inside that
vocabulary: quality before quantity, context before candle, and WAIT whenever
the setup is incomplete.

## Doctrine Setup Types

- Trend pullback: trade with a clear trend after a controlled pullback.
- Breakout with follow-through: require a breakout and continued acceptance beyond the level.
- Breakout pullback: test of a previously accepted breakout region.
- Failed breakout: look for rejection after price fails to hold beyond a range edge.
- Second entry: supported by the doctrine, but not emitted yet without robust detection.
- Range scalp: operate only near range extremes with strict targets.
- Reversal after climax: wait for exhaustion, signal quality, and room to target.
- No trade: the expected output when the setup is incomplete, unclear, in chop,
  in the middle of the range, or outside the playbook.

## Current Checklist

The current checklist estimates regime, signal-candle quality, important levels,
available room, risk/reward, and whether price is stuck in the middle of a range.
It now emits a native `doctrine_setup_type` while preserving the older
`setup_type` field for compatibility. It intentionally prefers `WAIT` and
`NO_TRADE` unless the setup is clear enough.

Native doctrine types currently emitted by the checklist are:
`TREND_PULLBACK`, `BREAKOUT_WITH_FOLLOW_THROUGH`, `BREAKOUT_PULLBACK`,
`FAILED_BREAKOUT`, `REVERSAL_AFTER_CLIMAX`, `RANGE_EXTREME_SCALP`, and
`NO_TRADE`. `SECOND_ENTRY` remains doctrine-supported but not emitted until the
project has a reliable first-failure/second-attempt detector.

## Session Context Adjustments

When a `MarketContext` is supplied (`evaluate(frame, context=...)`), the checklist
applies light, non-aggressive nudges on top of the base score:

- `is_middle_of_range` → penalize with a reason.
- `session_behavior == CHOP` → penalize (config `strategy.penalize_chop`).
- Trend alignment (config `strategy.prefer_trend_alignment`): favor LONG in
  `TREND_UP` / `STRONG_OPEN_UP`, favor SHORT in `TREND_DOWN` / `STRONG_OPEN_DOWN`,
  and penalize trades against the session.

These only adjust the score; context never forces a trade. When behavior is
`UNKNOWN` and the score is low, the checklist stays `WAIT`. A compliance check
runs at the checklist boundary; if a would-be `VALID` decision carries a setup
outside the doctrine, it is downgraded and marked with `doctrine_violations`. See
[market_context.md](market_context.md).

## Replay vs. Backtest

Both the replay player and the loop-based backtest evaluate the checklist with the
same no-lookahead `MarketContext`, so their decisions are aligned — the backtest is
not a separate, more permissive strategy. The backtest engine still simplifies
execution: entry at the decision candle's close, a fixed stop/target from
`risk.min_stop_points` and `risk.min_reward_risk`, a short (≈4-candle) exit
horizon, and candle-level fills. `backtest.slippage_points` is charged per side:
once on entry and once on exit. Treat its P&L as a deterministic baseline for
comparison, never as a performance promise or a model of real fills.

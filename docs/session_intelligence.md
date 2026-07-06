# Session Intelligence

Phase 1 enriches every replayed/backtested candle with session context: which
trading day it belongs to, where price sits relative to key levels, what phase of
the session it is, and how the session is behaving. Everything here is computed
**without lookahead**.

## No-Lookahead Guarantee

For candle `N`, every value uses only candles up to and including `N`.

- Previous-day levels only ever read **completed** prior trading days.
- Current-day high/low/open/VWAP are strictly "so far" — running values over the
  candles seen up to `N`.
- The initial balance is anchored to the configured `market.session_start`, not
  the first candle available in the CSV. It stays `None` until the official
  window has fully elapsed and the opening-window candles are present.

The replay player slices data as `frame.iloc[: N + 1]` and passes the current
session's slice to the builder, so future candles are structurally unavailable.
Dedicated tests (`test_vwap`, `test_session_levels`, `test_context_builder`,
`test_replay_market_context`) assert the absence of lookahead.

## Sessions (`data/sessions.py`)

- `add_session_date(df, timezone)` — tags each row with its **local** trading day.
- `filter_session_hours(df, start, end, timezone)` — keeps only in-session candles.
- `split_sessions(...)` / `get_available_sessions(...)` / `get_session_df(...)` —
  slice by trading day.
- `detect_session_gaps(df, expected_timeframe)` — intra-session holes.

Timestamps that are timezone-aware are converted to the configured timezone;
naive timestamps are treated as already being in that timezone. The `session_date`
always reflects the local trading calendar. Inputs are never mutated in place.

## VWAP (`features/vwap.py`)

`compute_vwap_so_far(df)` uses `typical = (high + low + close) / 3` and
`vwap = cumsum(typical * volume) / cumsum(volume)`. Cumulative sums are causal, so
there is no lookahead. When a `session_date` column is present the cumulative sums
reset per day. If accumulated volume is zero (e.g. a leading zero-volume candle),
VWAP falls back to `close` so the series never contains NaN/inf.

## Session Levels (`features/session_levels.py`)

`SessionLevels` carries: previous-day high/low/close, current-day open,
current-day high/low so far, initial-balance high/low, and VWAP. Initial balance
is `None` until `initial_balance_minutes` have passed since the configured
`market.session_start`. If the CSV starts late or has a gap inside the opening
window, the IB remains `None` instead of silently shifting to a later window.

## Multi-Day Sample

Previous-day levels only have meaning once a **completed** prior session exists in
the dataset. The default `data/sample/win_5m_sample.csv` has a single session, so
`previous_day_high/low/close` are always `None`. To exercise the cross-day path
end-to-end there is a **synthetic compact sample**:

- File: `data/sample/win_5m_multi_day_sample.csv`
- Config: `configs/win_5m_multi_day.yaml`
- Three sessions, each `09:00–11:00` at 5m (25 candles/day, deterministic,
  quality score 100):
  - `2026-06-29` — range / chop
  - `2026-06-30` — trend up
  - `2026-07-01` — failed breakout then trend down

It is intentionally compact (two hours per day, not the full `09:00–18:00`) to
keep a fresh checkout fast; the initial-balance window (60 minutes) still fits
inside each session so it is fully exercised.

A second fixture, `data/sample/win_5m_multi_day_trade_sample.csv` with
`configs/win_5m_multi_day_trade.yaml`, exists only to exercise the trade/report
path across multiple sessions. It intentionally produces deterministic trades so
`trades.csv`, costs and PnL summaries are covered by tests; it is not a
performance claim.

### Verifying previous-day levels

```bash
market-copilot replay --config configs/win_5m_multi_day.yaml --date 2026-06-30 --output reports/runs
market-copilot replay --config configs/win_5m_multi_day.yaml --date 2026-07-01 --output reports/runs
```

In `decisions.jsonl`, every candle of `2026-06-30` carries the `2026-06-29`
high/low/close as `previous_day_*`, and every candle of `2026-07-01` carries the
`2026-06-30` high/low/close. Because they read only completed prior days, these
values are constant across the whole current session and never pick up the
current day's own (possibly higher) extreme — the no-lookahead guarantee. The
end-to-end assertions live in `tests/test_multi_day_session.py`.

### Verifying the initial balance

The initial balance is the high/low of the official
`market.session_start .. market.session_start + initial_balance_minutes` window.
On the compact sample (5m candles, 60-minute window) that is the first
12 candles (`09:00..09:55`). Before the window fully elapses the fields stay
`None`; from `10:00` onward they are filled and then **frozen** — later candles,
even those making new highs, never move them. This is what "causal" means here,
and `test_initial_balance_is_causal` checks it against the replayed decisions.
If data starts at `09:10`, the IB does not slide to `09:10..10:10`; it remains
`None`. `test_initial_balance_anchored_to_session_start` and
`test_initial_balance_missing_open_window_returns_none_or_warning` cover those
regressions.

## Session Phases (`features/session_classifier.py`)

For WIN's default `09:00–18:00`:

| Phase       | Window          |
|-------------|-----------------|
| PRE_MARKET  | before 09:00    |
| OPENING     | 09:00 – 10:00   |
| MORNING     | 10:00 – 12:00   |
| MIDDAY      | 12:00 – 14:00   |
| AFTERNOON   | 14:00 – 17:00   |
| CLOSING     | 17:00 – 18:00   |
| AFTER_HOURS | 18:00 onwards   |

Boundaries are configurable under `session:` in the YAML config. Unparseable
timestamps yield `UNKNOWN`.

## Session Behaviors

`classify_session_behavior(...)` returns a `SessionBehavior` plus human-readable
reasons, using simple, deterministic, first-match-wins heuristics. The match order
is: `STRONG_OPEN_*` → `FAILED_BREAKOUT_*` → `CLIMAX_*` → `TREND_*` →
`BREAKOUT_ATTEMPT_*` → `CHOP` → `RANGE` → `WEAK_OPEN` → `UNKNOWN`.

- `STRONG_OPEN_UP` / `STRONG_OPEN_DOWN` — opening drive with range expansion.
- `WEAK_OPEN` — opening without a clear drive.
- `TREND_UP` / `TREND_DOWN` — sustained higher/lower closes on the right side of
  VWAP with fresh extremes and no strong rejection wick.
- `RANGE` — oscillation around VWAP inside the day range.
- `CHOP` — small overlapping bodies with little net direction.
- `BREAKOUT_ATTEMPT_UP/DOWN` — testing an **established** level (a high/low that
  already stood before recent candles, the previous-day extreme, or the initial
  balance) and closing near it.
- `FAILED_BREAKOUT_UP/DOWN` — a poke beyond a level that closed back inside.
- `CLIMAX_UP/DOWN` — a run of strong candles far from VWAP.
- `UNKNOWN` — not enough data or no dominant behavior.

`TREND_*` is deliberately evaluated **before** `BREAKOUT_ATTEMPT_*`. A sustained
directional push keeps printing fresh extremes; if breakout were checked first,
every new high would read as an endless "breakout attempt" and mask the trend
(this was a real bug — the trend-up day of the sample classified as
`BREAKOUT_ATTEMPT_UP` on 23/25 candles before the fix; it now reads `TREND_UP`).

## Limitations

- Heuristics are intentionally simple and auditable, not predictive. They are
  meant to be inspected and tuned, not trusted blindly.
- Behavior thresholds are tuned for index-futures point scales; other instruments
  may need adjusted `level_near_threshold_points` and classifier config.
- Previous-day levels require the prior session to be present in the dataset.
- There is no real intraday tick/volume microstructure — only OHLCV candles.

## The multi-day sample is a fixture, not evidence

`data/sample/win_5m_multi_day_sample.csv` is a **synthetic compact** fixture:

- Three sessions of only ~2h each (`09:00–11:00`), not the full `09:00–18:00`.
- Exists to exercise the plumbing of previous-day levels, the initial balance and
  the no-lookahead guarantee end-to-end — nothing more.
- It does **not** prove performance and carries no real microstructure.
- Its trend-up day (`2026-06-30`) is almost perfectly monotonic and its sessions
  chain with no overnight gap. Do not read it as evidence of operational
  robustness; it is idealized on purpose.
- The real next step is importing a Profit/MT5 CSV with multiple real sessions
  (pullbacks, gaps, low-liquidity opens) and re-running the same commands.

# Risk Rules

The risk manager exists to block trades that are outside the plan.

Initial rules:

- Limit risk per trade as a percentage of current capital.
- Stop trading after the configured maximum daily loss.
- Stop trading after the configured maximum number of trades per day.
- Reject stops below the minimum or above the maximum configured point distance.
- Size positions using point value and stop distance.
- Clamp contracts between configured minimum and maximum.
- Prefer no trade when price is in the middle of a range.
- Do not use uncontrolled leverage.
- Do not send real orders or connect to a real broker.

For WIN, the starter config uses `point_value: 0.20`, `tick_size: 5`, `min_contracts: 1`, and `max_contracts: 5`.

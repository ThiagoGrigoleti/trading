# Data Quality Gate

Replay and backtest do not run blindly on arbitrary CSV files. Before a run starts,
`market-copilot` audits the OHLCV dataset, applies a quality gate, and records the
result in the run summary and HTML report.

## Policy

Default thresholds:

- `min_score_ok: 90`
- `min_score_warn: 70`
- `block_on_errors: true`
- `block_on_invalid_ohlc: true`
- `block_on_duplicate_timestamps: true`
- `block_on_missing_required_columns: true`

Gate statuses:

- `APPROVED`: score is at least `min_score_ok` and no serious errors were found.
- `WARNING`: score is between `min_score_warn` and `min_score_ok`.
- `BLOCKED`: score is below `min_score_warn`, or a configured serious error exists.

Warnings are useful for exploratory replay, but they are still recorded as an
override when the user chooses to continue.

## Overrides

Continue with warning-level data:

```bash
market-copilot replay --config configs/win_5m.yaml --allow-low-quality
market-copilot backtest --config configs/win_5m.yaml --allow-low-quality
```

Force an explicit override:

```bash
market-copilot replay --config configs/win_5m.yaml --force
market-copilot backtest --config configs/win_5m.yaml --force
```

`--force` records `override_used: true` in `summary.json`. It does not make an
unparseable CSV valid; schema and numeric parsing still need to be usable by the
replay/backtest loaders.

## Manual Gate Inspection

Use `gate-data` to inspect the gate without starting replay or backtest:

```bash
market-copilot gate-data --input data/sample/formats/generic_win_5m.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo
market-copilot gate-data --input data/sample/bad/win_5m_gap_warning.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo --allow-low-quality
market-copilot gate-data --input data/sample/bad/win_5m_invalid_ohlc.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo --force
```

Write the inspection payload:

```bash
market-copilot gate-data --input data/sample/bad/win_5m_gap_warning.csv --timeframe 5m --session-start 09:00 --session-end 18:00 --timezone America/Sao_Paulo --output reports/data_quality/gate_gap_warning.json
```

The JSON contains `quality_report`, `gate_result`, `input_path`, and
`generated_at`.

Makefile shortcuts:

```bash
make gate-good
make gate-warning
make gate-blocked
```

## Example Fixtures

- `data/sample/formats/generic_win_5m.csv`: expected `APPROVED`.
- `data/sample/bad/win_5m_gap_warning.csv`: gap warning and lower quality score.
- `data/sample/bad/win_5m_zero_volume_warning.csv`: many zero-volume candles.
- `data/sample/bad/win_5m_out_of_session_warning.csv`: candles outside 09:00-18:00.
- `data/sample/bad/win_5m_duplicate_timestamp.csv`: expected `BLOCKED`.
- `data/sample/bad/win_5m_invalid_ohlc.csv`: expected `BLOCKED`.

## Catalog Integration

Imported and fetched datasets are registered with a stable ID:

```text
<symbol>_<timeframe>_<source>_<sha256_short>
```

Example:

```text
WIN_5m_profit_a1b2c3d4
```

Use the catalog directly:

```bash
market-copilot list-datasets
market-copilot show-dataset --id WIN_5m_profit_a1b2c3d4
market-copilot replay --dataset WIN_5m_profit_a1b2c3d4 --output reports/runs
market-copilot backtest --dataset WIN_5m_profit_a1b2c3d4
```

When `--dataset` is used, the command resolves the CSV path from the catalog,
loads available metadata, applies symbol/timeframe/timezone/session values when
present, runs the quality gate, and writes the dataset ID into the run summary.

## Run Summary Fields

`summary.json` includes:

```json
{
  "dataset_id": "WIN_5m_profit_a1b2c3d4",
  "data_quality": {
    "quality_score": 100,
    "gate_status": "APPROVED",
    "gate_reasons": [],
    "warnings": [],
    "errors": [],
    "dataset_metadata_path": "data/imported/win_5m_profit.metadata.json",
    "dataset_sha256": "...",
    "override_used": false
  }
}
```

The same information appears in the static `report.html` under the
`Data Quality` section.

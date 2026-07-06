import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import pandas as pd
import typer
from rich.console import Console
from rich.table import Table

from market_copilot import __version__
from market_copilot.backtest.engine import run_backtest
from market_copilot.config.loader import load_app_config
from market_copilot.config.settings import AppConfig
from market_copilot.data.external.dataset_profiles import list_dataset_profiles
from market_copilot.data.external.histdata_source import import_histdata_dataset
from market_copilot.data.external.kaggle_source import (
    KaggleConfigurationError,
    KaggleExternalSource,
)
from market_copilot.data.external.zip_importer import (
    describe_csv,
    import_local_external_dataset,
    inspect_external_path,
)
from market_copilot.data.importers.base import INTERNAL_COLUMNS, importer_from_name, to_float_series
from market_copilot.data.quality.checks import audit_ohlcv
from market_copilot.data.quality.context import (
    DataQualityGateError,
    prepare_data_quality_context,
    read_ohlcv_for_audit,
)
from market_copilot.data.quality.gate import DataQualityGate, QualityGateResult
from market_copilot.data.quality.report import DataQualityReport, write_quality_report
from market_copilot.data.sources.registry import get_data_source
from market_copilot.data.storage.catalog import DatasetCatalog
from market_copilot.data.storage.writer import write_dataset
from market_copilot.data.validators import DataValidationError, validate_ohlcv_csv
from market_copilot.replay.player import (
    ReplaySessionNotFoundError,
    create_run_dir,
    run_replay,
)
from market_copilot.reports.html_report import write_html_report
from market_copilot.reports.session_report import (
    load_summary,
    summarize_decisions,
    write_summary_json,
)
from market_copilot.reports.summary import result_as_rows
from market_copilot.reports.trade_journal import (
    load_decisions_jsonl,
    load_trades_csv,
    write_decisions_csv,
    write_decisions_jsonl,
    write_trades_csv,
)

app = typer.Typer(
    name="market-copilot",
    help="Replay and backtest a deterministic trading checklist with OHLCV CSV data.",
    no_args_is_help=True,
)
external_app = typer.Typer(help="Optional public/semi-public dataset helpers.")
app.add_typer(external_app, name="external")
console = Console()
DEFAULT_CONFIG = Path("configs/win_5m.yaml")
DEFAULT_IMPORT_OUTPUT = Path("data/imported/dataset.csv")
DEFAULT_QUALITY_OUTPUT = Path("reports/data_quality/quality.json")


@app.command()
def doctor() -> None:
    """Show environment and safety status."""
    table = Table(title="market-copilot doctor")
    table.add_column("check")
    table.add_column("status")
    table.add_row("package", f"market-copilot {__version__}")
    table.add_row("execution", "live broker execution disabled")
    table.add_row("llm", "real API calls disabled")
    table.add_row("data", "CSV OHLCV mode")
    console.print(table)


@external_app.command("list-profiles")
def external_list_profiles() -> None:
    """List optional external dataset profiles."""
    table = Table(title="External dataset profiles")
    for column in [
        "id",
        "provider",
        "expected_market",
        "timeframe",
        "requires_auth",
        "use",
    ]:
        table.add_column(column, no_wrap=column in {"id", "provider"})
    for profile in list_dataset_profiles():
        table.add_row(
            profile.id,
            profile.provider,
            profile.expected_market,
            profile.expected_timeframe,
            str(profile.requires_auth),
            profile.recommended_use,
        )
    console.print(table)


@external_app.command("fetch")
def external_fetch(
    profile: Annotated[str, typer.Option("--profile")],
    output_dir: Annotated[Path, typer.Option("--output-dir")] = Path("data/external/raw"),
) -> None:
    """Fetch a supported external dataset profile when optional credentials exist."""
    try:
        result = KaggleExternalSource().fetch(profile, output_dir=output_dir)
    except (KaggleConfigurationError, Exception) as exc:
        console.print(f"[red]External fetch failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    table = Table(title="External fetch")
    table.add_column("field")
    table.add_column("value")
    table.add_row("profile", result.profile_id)
    table.add_row("slug", result.slug)
    table.add_row("download_dir", str(result.download_dir))
    table.add_row("csv_candidates", str(len(result.csv_files)))
    for csv_file in result.csv_files:
        table.add_row("csv", str(csv_file))
    console.print(table)


@external_app.command("inspect")
def external_inspect(
    path: Annotated[Path, typer.Option("--path")],
    file_pattern: Annotated[str | None, typer.Option("--file-pattern")] = None,
) -> None:
    """Inspect CSV candidates in a local external path, zip or directory."""
    try:
        candidates = inspect_external_path(path, file_pattern=file_pattern)
    except Exception as exc:
        console.print(f"[red]External inspect failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    table = Table(title="External inspect")
    table.add_column("csv")
    table.add_column("columns")
    table.add_column("sample_rows", justify="right")
    table.add_column("error")
    for candidate in candidates:
        description = describe_csv(candidate)
        table.add_row(
            str(candidate),
            ", ".join(description.get("columns", [])),
            str(description.get("rows_sampled", "")),
            str(description.get("error", "")),
        )
    console.print(table)


@external_app.command("import-local")
def external_import_local(
    profile: Annotated[str, typer.Option("--profile")],
    input_path: Annotated[Path, typer.Option("--input")],
    output: Annotated[Path, typer.Option("--output")],
    symbol: Annotated[str, typer.Option("--symbol")],
    timeframe: Annotated[str, typer.Option("--timeframe")],
    timezone: Annotated[str, typer.Option("--timezone")] = "America/Sao_Paulo",
    csv_format: Annotated[str, typer.Option("--format")] = "auto",
    file_pattern: Annotated[str | None, typer.Option("--file-pattern")] = None,
    session_start: Annotated[str, typer.Option("--session-start")] = "09:00",
    session_end: Annotated[str, typer.Option("--session-end")] = "18:00",
    write_config: Annotated[Path | None, typer.Option("--write-config")] = None,
) -> None:
    """Import a manually downloaded external ZIP/CSV into the internal contract."""
    try:
        result = import_local_external_dataset(
            profile_id=profile,
            input_path=input_path,
            output_path=output,
            symbol=symbol,
            timeframe=timeframe,
            timezone=timezone,
            csv_format=csv_format,
            file_pattern=file_pattern,
            session_start=session_start,
            session_end=session_end,
            write_config=write_config,
        )
    except Exception as exc:
        console.print(f"[red]External import failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    _print_quality_summary("Import complete", result.quality_report, output)
    console.print(f"gate_status: {result.gate_result.status.value}")
    console.print(f"dataset_id: {result.catalog_entry.get('id', '')}")
    if result.config_path is not None:
        console.print(f"config: {result.config_path}")


@external_app.command("import-histdata")
def external_import_histdata(
    input_path: Annotated[Path, typer.Option("--input")],
    output: Annotated[Path, typer.Option("--output")],
    symbol: Annotated[str, typer.Option("--symbol")],
    source_timezone: Annotated[str, typer.Option("--source-timezone")] = "America/New_York",
    target_timezone: Annotated[str, typer.Option("--target-timezone")] = "America/Sao_Paulo",
    resample: Annotated[str | None, typer.Option("--resample")] = None,
    session_start: Annotated[str, typer.Option("--session-start")] = "09:00",
    session_end: Annotated[str, typer.Option("--session-end")] = "18:00",
    write_config: Annotated[Path | None, typer.Option("--write-config")] = None,
) -> None:
    """Import local HistData-style headerless semicolon CSV."""
    try:
        result = import_histdata_dataset(
            input_path=input_path,
            output_path=output,
            symbol=symbol,
            source_timezone=source_timezone,
            target_timezone=target_timezone,
            resample_rule=resample,
            session_start=session_start,
            session_end=session_end,
            write_config=write_config,
        )
    except Exception as exc:
        console.print(f"[red]External HistData import failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    _print_quality_summary("External HistData import complete", result.quality_report, output)
    console.print(f"gate_status: {result.gate_result.status.value}")
    console.print(f"dataset_id: {result.catalog_entry.get('id', '')}")
    if result.config_path is not None:
        console.print(f"config: {result.config_path}")


@app.command("validate-data")
def validate_data(csv_path: Path) -> None:
    """Validate an OHLCV CSV file."""
    try:
        report = validate_ohlcv_csv(csv_path, raise_on_error=True)
    except DataValidationError as exc:
        console.print(f"[red]Invalid data:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(
        f"[green]Valid OHLCV CSV[/green]: {csv_path} ({report.rows} rows checked)"
    )


@app.command("import-data")
def import_data(
    input_path: Annotated[Path, typer.Option("--input")],
    output: Annotated[Path, typer.Option("--output")] = DEFAULT_IMPORT_OUTPUT,
    csv_format: Annotated[str, typer.Option("--format")] = "generic",
    symbol: Annotated[str, typer.Option("--symbol")] = "WIN",
    timeframe: Annotated[str, typer.Option("--timeframe")] = "5m",
    timezone: Annotated[str, typer.Option("--timezone")] = "America/Sao_Paulo",
) -> None:
    """Import and normalize a local market-data CSV."""
    try:
        frame = importer_from_name(csv_format).import_csv(input_path, timezone=timezone)
    except Exception as exc:
        console.print(f"[red]Import failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    quality = audit_ohlcv(frame, expected_timeframe=timeframe, timezone=timezone)
    metadata = write_dataset(
        frame,
        output,
        symbol=symbol,
        timeframe=timeframe,
        source=csv_format,
        timezone=timezone,
        quality_report=quality,
        command_used=f"import-data --input {input_path} --output {output}",
    )
    DatasetCatalog().register_dataset(metadata)
    _print_quality_summary("Import complete", quality, output)


@app.command("fetch-data")
def fetch_data(
    source: Annotated[str, typer.Option("--source")],
    symbol: Annotated[str, typer.Option("--symbol")],
    timeframe: Annotated[str, typer.Option("--timeframe")],
    output: Annotated[Path, typer.Option("--output")],
    start: Annotated[str | None, typer.Option("--start")] = None,
    end: Annotated[str | None, typer.Option("--end")] = None,
    limit: Annotated[int | None, typer.Option("--limit")] = None,
    timezone: Annotated[str, typer.Option("--timezone")] = "America/Sao_Paulo",
) -> None:
    """Fetch market data from an optional external source and normalize it."""
    try:
        source_adapter = get_data_source(source)
        frame = source_adapter.fetch_ohlcv(
            symbol=symbol,
            timeframe=timeframe,
            start=_parse_optional_datetime(start),
            end=_parse_optional_datetime(end),
            limit=limit,
            timezone=timezone,
        )
    except Exception as exc:
        console.print(f"[red]Fetch failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    quality = audit_ohlcv(frame, expected_timeframe=timeframe, timezone=timezone)
    metadata = write_dataset(
        frame,
        output,
        symbol=symbol,
        timeframe=timeframe,
        source=source,
        timezone=timezone,
        quality_report=quality,
        command_used=f"fetch-data --source {source} --symbol {symbol}",
    )
    DatasetCatalog().register_dataset(metadata)
    _print_quality_summary("Fetch complete", quality, output)


@app.command("audit-data")
def audit_data(
    input_path: Annotated[Path, typer.Option("--input")],
    timeframe: Annotated[str, typer.Option("--timeframe")],
    session_start: Annotated[str, typer.Option("--session-start")] = "09:00",
    session_end: Annotated[str, typer.Option("--session-end")] = "18:00",
    timezone: Annotated[str, typer.Option("--timezone")] = "America/Sao_Paulo",
    output: Annotated[Path | None, typer.Option("--output")] = None,
) -> None:
    """Audit an internal OHLCV CSV and optionally write a JSON quality report."""
    frame = _read_ohlcv_for_audit(input_path)
    quality = audit_ohlcv(
        frame,
        expected_timeframe=timeframe,
        session_start=session_start,
        session_end=session_end,
        timezone=timezone,
    )
    if output is not None:
        write_quality_report(quality, output)
    _print_quality_summary("Data audit", quality, output or input_path)


@app.command("gate-data")
def gate_data(
    input_path: Annotated[Path, typer.Option("--input")],
    timeframe: Annotated[str, typer.Option("--timeframe")],
    session_start: Annotated[str, typer.Option("--session-start")] = "09:00",
    session_end: Annotated[str, typer.Option("--session-end")] = "18:00",
    timezone: Annotated[str, typer.Option("--timezone")] = "America/Sao_Paulo",
    allow_low_quality: Annotated[bool, typer.Option("--allow-low-quality")] = False,
    force: Annotated[bool, typer.Option("--force")] = False,
    output: Annotated[Path | None, typer.Option("--output")] = None,
) -> None:
    """Inspect the Data Quality Gate for an internal OHLCV CSV."""
    frame = read_ohlcv_for_audit(input_path)
    quality = audit_ohlcv(
        frame,
        expected_timeframe=timeframe,
        session_start=session_start,
        session_end=session_end,
        timezone=timezone,
    )
    gate_result = DataQualityGate().evaluate(quality)
    override_used = _gate_override_used(
        gate_result,
        allow_low_quality=allow_low_quality,
        force=force,
    )
    if output is not None:
        _write_gate_result_json(
            output,
            input_path=input_path,
            quality=quality,
            gate_result=gate_result,
        )
    _print_gate_summary(
        "Data quality gate",
        quality=quality,
        gate_result=gate_result,
        input_path=input_path,
        override_used=override_used,
        output=output,
    )


@app.command("list-datasets")
def list_datasets() -> None:
    """List datasets registered in the local catalog."""
    datasets = DatasetCatalog().list_datasets()
    table = Table(title="Datasets")
    for column in [
        "id",
        "symbol",
        "timeframe",
        "source",
        "rows",
        "quality_score",
    ]:
        table.add_column(column, no_wrap=column == "id")
    for dataset in datasets:
        table.add_row(
            str(dataset.get("id", "")),
            str(dataset.get("symbol", "")),
            str(dataset.get("timeframe", "")),
            str(dataset.get("source", "")),
            str(dataset.get("rows", "")),
            str(dataset.get("quality_score", "")),
        )
    console.print(table)


@app.command("show-dataset")
def show_dataset(dataset_id: Annotated[str, typer.Option("--id")]) -> None:
    """Show one dataset registered in the local catalog."""
    dataset = DatasetCatalog().get_dataset(dataset_id)
    if dataset is None:
        console.print(f"[red]Dataset not found:[/red] {dataset_id}")
        raise typer.Exit(code=1)

    table = Table(title=f"Dataset {dataset_id}")
    table.add_column("field")
    table.add_column("value")
    for key in [
        "id",
        "symbol",
        "timeframe",
        "source",
        "rows",
        "first_timestamp",
        "last_timestamp",
        "timezone",
        "quality_score",
        "sha256",
        "path",
        "metadata_path",
    ]:
        if key in dataset:
            table.add_row(key, str(dataset.get(key, "")))
    console.print(table)


@app.command()
def replay(
    config: Annotated[Path, typer.Option("--config", "-c")] = DEFAULT_CONFIG,
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("reports/runs"),
    max_candles: Annotated[int | None, typer.Option("--max-candles")] = None,
    date: Annotated[str | None, typer.Option("--date")] = None,
    dataset: Annotated[str | None, typer.Option("--dataset")] = None,
    allow_low_quality: Annotated[bool, typer.Option("--allow-low-quality")] = False,
    force: Annotated[bool, typer.Option("--force")] = False,
) -> None:
    """Replay candles one by one without looking ahead."""
    app_config = load_app_config(config)
    dataset_entry = _apply_dataset_to_config(app_config, dataset)
    data_quality = _prepare_data_quality_or_exit(
        app_config,
        dataset_entry=dataset_entry,
        allow_low_quality=allow_low_quality,
        force=force,
    )
    try:
        replay_result = run_replay(
            app_config,
            output_root=output,
            max_candles=max_candles,
            data_quality=data_quality,
            session_date=date,
        )
    except ReplaySessionNotFoundError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    table = Table(title=f"Replay {app_config.market.symbol} {app_config.market.timeframe}")
    table.add_column("timestamp")
    table.add_column("status")
    table.add_column("direction")
    table.add_column("setup")
    table.add_column("score", justify="right")
    table.add_column("reason")

    for decision in replay_result.decisions:
        table.add_row(
            str(decision["timestamp"]),
            str(decision["status"]),
            str(decision["direction"]),
            str(decision["setup_type"]),
            str(decision["score"]),
            str(decision["reasons"][0]) if decision["reasons"] else "",
        )

    console.print(table)
    console.print(f"[green]Replay complete[/green] artifacts: {replay_result.run_dir}")


@app.command()
def backtest(
    config: Annotated[Path, typer.Option("--config", "-c")] = DEFAULT_CONFIG,
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("reports/runs"),
    dataset: Annotated[str | None, typer.Option("--dataset")] = None,
    allow_low_quality: Annotated[bool, typer.Option("--allow-low-quality")] = False,
    force: Annotated[bool, typer.Option("--force")] = False,
) -> None:
    """Run the simple loop-based backtest."""
    app_config = load_app_config(config)
    dataset_entry = _apply_dataset_to_config(app_config, dataset)
    data_quality = _prepare_data_quality_or_exit(
        app_config,
        dataset_entry=dataset_entry,
        allow_low_quality=allow_low_quality,
        force=force,
    )
    result = run_backtest(app_config)

    table = Table(title=f"Backtest {app_config.market.symbol} {app_config.market.timeframe}")
    table.add_column("metric")
    table.add_column("value", justify="right")
    for metric, value in result_as_rows(result):
        table.add_row(metric, value)
    console.print(table)

    if result.trades:
        trades = Table(title="Trades")
        trade_columns = ["entry_time", "exit_time", "direction", "setup_type", "contracts", "pnl"]
        for column in trade_columns:
            trades.add_column(column)
        for trade in result.trades:
            trades.add_row(*(str(trade[column]) for column in trade_columns))
        console.print(trades)

    run_dir = _write_backtest_report(
        app_config,
        result.trades,
        output,
        data_quality=data_quality,
    )
    console.print(f"[green]Backtest report[/green]: {run_dir / 'report.html'}")


@app.command()
def report(run: Annotated[Path, typer.Option("--run")]) -> None:
    """Regenerate report.html for an existing replay or backtest run."""
    summary_path = run / "summary.json"
    if not summary_path.exists():
        console.print(f"[red]Run summary not found:[/red] {summary_path}")
        raise typer.Exit(code=1)

    summary = load_summary(summary_path)
    decisions = load_decisions_jsonl(run / "decisions.jsonl")
    trades = load_trades_csv(run / "trades.csv")
    output_path = write_html_report(run, summary, decisions, trades)
    console.print(f"[green]Report written[/green]: {output_path}")


def _write_backtest_report(
    app_config: AppConfig,
    trades: list[dict[str, Any]],
    output_root: Path,
    *,
    data_quality: dict[str, Any] | None = None,
) -> Path:
    run_dir = create_run_dir(output_root, prefix="backtest")
    decisions: list[dict[str, object]] = []
    summary = summarize_decisions(
        decisions,
        trades=trades,
        symbol=app_config.market.symbol,
        timeframe=app_config.market.timeframe,
        total_candles=0,
        data_quality=data_quality,
        dataset_id=_dataset_id_from_quality(data_quality),
    )
    write_decisions_jsonl(decisions, run_dir / "decisions.jsonl")
    write_decisions_csv(decisions, run_dir / "decisions.csv")
    write_trades_csv(trades, run_dir / "trades.csv")
    write_summary_json(summary, run_dir / "summary.json")
    write_html_report(run_dir, summary, decisions, trades)
    return run_dir


def _apply_dataset_to_config(
    app_config: AppConfig, dataset_id: str | None
) -> dict[str, Any] | None:
    if dataset_id is None:
        return None

    dataset = DatasetCatalog().get_dataset(dataset_id)
    if dataset is None:
        console.print(f"[red]Dataset not found:[/red] {dataset_id}")
        raise typer.Exit(code=1)
    if not dataset.get("path"):
        console.print(f"[red]Dataset has no CSV path:[/red] {dataset_id}")
        raise typer.Exit(code=1)

    app_config.backtest.data_path = Path(str(dataset["path"]))
    if dataset.get("symbol"):
        app_config.market.symbol = str(dataset["symbol"])
    if dataset.get("timeframe"):
        app_config.market.timeframe = str(dataset["timeframe"])
    if dataset.get("timezone"):
        app_config.market.timezone = str(dataset["timezone"])
    _apply_session_metadata(app_config, dataset)
    return dataset


def _apply_session_metadata(app_config: AppConfig, dataset: dict[str, Any]) -> None:
    extra = dataset.get("extra")
    extra_values = extra if isinstance(extra, dict) else {}
    session_start = dataset.get("session_start") or extra_values.get("session_start")
    session_end = dataset.get("session_end") or extra_values.get("session_end")
    if session_start:
        app_config.market.session_start = str(session_start)
    if session_end:
        app_config.market.session_end = str(session_end)


def _prepare_data_quality_or_exit(
    app_config: AppConfig,
    *,
    dataset_entry: dict[str, Any] | None,
    allow_low_quality: bool,
    force: bool,
) -> dict[str, Any]:
    try:
        return prepare_data_quality_context(
            app_config,
            dataset_entry=dataset_entry,
            allow_low_quality=allow_low_quality,
            force=force,
        ).summary
    except DataQualityGateError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc


def _dataset_id_from_quality(data_quality: dict[str, Any] | None) -> str | None:
    if data_quality is None:
        return None
    dataset_id = data_quality.get("dataset_id")
    return str(dataset_id) if dataset_id else None


def _parse_optional_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value)


def _read_ohlcv_for_audit(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    if "timestamp" in frame:
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce")
    for column in INTERNAL_COLUMNS:
        if column != "timestamp" and column in frame:
            frame[column] = to_float_series(frame[column])
    return frame


def _gate_override_used(
    gate_result: QualityGateResult,
    *,
    allow_low_quality: bool,
    force: bool,
) -> bool:
    if gate_result.can_run:
        return False
    if force:
        return True
    return allow_low_quality and gate_result.status.value == "WARNING"


def _write_gate_result_json(
    path: Path,
    *,
    input_path: Path,
    quality: DataQualityReport,
    gate_result: QualityGateResult,
) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "quality_report": quality.to_dict(),
        "gate_result": asdict(gate_result),
        "input_path": str(input_path),
        "generated_at": datetime.now(tz=UTC).isoformat(),
    }
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return output


def _print_quality_summary(title: str, quality: DataQualityReport, path: Path) -> None:
    table = Table(title=title)
    table.add_column("metric")
    table.add_column("value")
    table.add_row("path", str(path))
    table.add_row("quality_score", str(quality.quality_score))
    table.add_row("rows", str(quality.row_count))
    table.add_row("period", f"{quality.first_timestamp} -> {quality.last_timestamp}")
    table.add_row("duplicates", str(quality.duplicate_timestamps_count))
    table.add_row("invalid_ohlc", str(quality.invalid_ohlc_count))
    table.add_row("gaps", str(quality.gaps_count))
    table.add_row("out_of_session", str(quality.out_of_session_count))
    if quality.warnings:
        table.add_row("warnings", "; ".join(quality.warnings))
    if quality.errors:
        table.add_row("errors", "; ".join(quality.errors))
    console.print(table)


def _print_gate_summary(
    title: str,
    *,
    quality: DataQualityReport,
    gate_result: QualityGateResult,
    input_path: Path,
    override_used: bool,
    output: Path | None,
) -> None:
    table = Table(title=title)
    table.add_column("metric")
    table.add_column("value")
    table.add_row("input_path", str(input_path))
    table.add_row("quality_score", str(quality.quality_score))
    table.add_row("gate_status", gate_result.status.value)
    table.add_row("can_run", str(gate_result.can_run))
    table.add_row("requires_override", str(gate_result.requires_override))
    table.add_row("override_used", str(override_used))
    table.add_row("warnings", _join_messages(gate_result.warnings))
    table.add_row("errors", _join_messages(gate_result.errors))
    table.add_row("reasons", _join_messages(gate_result.reasons))
    if output is not None:
        table.add_row("output", str(output))
    console.print(table)


def _join_messages(values: list[str]) -> str:
    return "; ".join(values) if values else "-"


def main() -> None:
    app()


if __name__ == "__main__":
    main()

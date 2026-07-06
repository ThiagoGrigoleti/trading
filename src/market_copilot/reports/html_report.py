from __future__ import annotations

import html
from pathlib import Path
from typing import Any


def write_html_report(
    run_dir: Path | str,
    summary: dict[str, Any],
    decisions: list[dict[str, Any]],
    trades: list[dict[str, Any]] | None = None,
) -> Path:
    output_dir = Path(run_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "report.html"
    output_path.write_text(render_html_report(summary, decisions, trades or []), encoding="utf-8")
    return output_path


def render_html_report(
    summary: dict[str, Any],
    decisions: list[dict[str, Any]],
    trades: list[dict[str, Any]],
) -> str:
    cards = _metric_cards(summary)
    latest_decisions = decisions[-20:]
    symbol = escape(summary.get("symbol", ""))
    timeframe = escape(summary.get("timeframe", ""))
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <title>market-copilot report</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 32px; color: #1f2933; }}
    h1, h2 {{ margin-bottom: 8px; }}
    .muted {{ color: #64748b; }}
    .cards {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 12px;
    }}
    .card {{ border: 1px solid #d7dee8; border-radius: 6px; padding: 12px; background: #f8fafc; }}
    .label {{ font-size: 12px; text-transform: uppercase; color: #64748b; }}
    .value {{ font-size: 24px; font-weight: 700; margin-top: 4px; }}
    table {{ border-collapse: collapse; width: 100%; margin: 16px 0 28px; font-size: 14px; }}
    th, td {{ border: 1px solid #d7dee8; padding: 8px; text-align: left; vertical-align: top; }}
    th {{ background: #eef2f7; }}
    footer {{ border-top: 1px solid #d7dee8; margin-top: 32px; padding-top: 16px; }}
  </style>
</head>
<body>
  <h1>market-copilot</h1>
  <p class="muted">Resumo da Sessao {symbol} {timeframe}</p>
  <section class="cards">{cards}</section>
  <h2>Data Quality</h2>
  {_data_quality_section(summary.get("data_quality"))}
  <h2>Strategy Doctrine</h2>
  {_strategy_doctrine_section(summary)}
  <h2>Market Context</h2>
  {_market_context_section(summary, decisions)}
  <h2>Ultimas decisoes</h2>
  {_decisions_table(latest_decisions)}
  <h2>Motivos mais comuns</h2>
  {_reasons_table(summary.get("most_common_reasons", []))}
  <h2>Trades</h2>
  {_trades_table(trades)}
  <footer class="muted">
    Esta e uma ferramenta educacional de replay, pesquisa e disciplina operacional.
    Nao ha execucao real, conexao com corretora ou promessa de lucro.
  </footer>
</body>
</html>
"""


def escape(value: object) -> str:
    return html.escape("" if value is None else str(value))


def _metric_cards(summary: dict[str, Any]) -> str:
    keys = [
        "total_candles",
        "total_decisions",
        "total_valid",
        "total_wait",
        "total_invalid",
        "valid_long",
        "valid_short",
        "average_score",
        "trades_count",
        "win_rate",
        "net_result",
        "max_drawdown",
        "doctrine_compliance_rate",
        "invalid_setup_rate",
        "forbidden_terms_count",
    ]
    return "\n".join(
        f'<div class="card"><div class="label">{escape(key)}</div>'
        f'<div class="value">{escape(summary.get(key, "-"))}</div></div>'
        for key in keys
        if key in summary
    )


def _decisions_table(decisions: list[dict[str, Any]]) -> str:
    if not decisions:
        return "<p class=\"muted\">Nenhuma decisao registrada.</p>"
    rows = []
    for decision in decisions:
        reason = "; ".join(str(item) for item in decision.get("reasons", [])[:2])
        rows.append(
            "<tr>"
            f"<td>{escape(decision.get('timestamp'))}</td>"
            f"<td>{escape(decision.get('session_phase', '-'))}</td>"
            f"<td>{escape(decision.get('session_behavior', '-'))}</td>"
            f"<td>{escape(decision.get('status'))}</td>"
            f"<td>{escape(decision.get('direction'))}</td>"
            f"<td>{escape(decision.get('setup_type'))}</td>"
            f"<td>{escape(decision.get('score'))}</td>"
            f"<td>{escape(reason)}</td>"
            "</tr>"
        )
    return (
        "<table><thead><tr><th>timestamp</th><th>phase</th><th>behavior</th>"
        "<th>status</th><th>direction</th>"
        "<th>setup</th><th>score</th><th>reasons</th></tr></thead><tbody>"
        + "\n".join(rows)
        + "</tbody></table>"
    )


def _market_context_section(summary: dict[str, Any], decisions: list[dict[str, Any]]) -> str:
    phase_dist = summary.get("session_phase_distribution")
    behavior_dist = summary.get("session_behavior_distribution")
    if not isinstance(phase_dist, dict) and not isinstance(behavior_dist, dict):
        return "<p class=\"muted\">Nenhum contexto de mercado registrado.</p>"

    market_context = summary.get("market_context")
    context = market_context if isinstance(market_context, dict) else {}

    parts: list[str] = []
    dominant = summary.get("dominant_session_behavior") or context.get("dominant_session_behavior")
    if dominant:
        parts.append(f"<p>Comportamento dominante: <strong>{escape(dominant)}</strong></p>")
    parts.append("<h3>Distribuicao por fase</h3>")
    parts.append(_distribution_table(phase_dist, "phase"))
    parts.append("<h3>Distribuicao por comportamento</h3>")
    parts.append(_distribution_table(behavior_dist, "behavior"))
    parts.append("<h3>Market Levels</h3>")
    parts.append("<p class=\"muted\">Niveis finais do replay emitido.</p>")
    parts.append(_levels_table(context, decisions))
    parts.append("<h3>Proximity</h3>")
    parts.append("<p class=\"muted\">Quantas decisoes ficaram perto de cada nivel.</p>")
    parts.append(_proximity_table(context))
    return "\n".join(parts)


def _distribution_table(distribution: object, label: str) -> str:
    if not isinstance(distribution, dict) or not distribution:
        return "<p class=\"muted\">Nenhum registro.</p>"
    rows = [
        f"<tr><td>{escape(key)}</td><td>{escape(value)}</td></tr>"
        for key, value in distribution.items()
    ]
    return (
        f"<table><thead><tr><th>{escape(label)}</th><th>count</th></tr></thead><tbody>"
        + "\n".join(rows)
        + "</tbody></table>"
    )


_LEVEL_KEYS = [
    "previous_day_high",
    "previous_day_low",
    "previous_day_close",
    "current_day_open",
    "current_day_high_so_far",
    "current_day_low_so_far",
    "initial_balance_high",
    "initial_balance_low",
    "vwap",
]

_PROXIMITY_ROWS = [
    ("near_vwap_count", "perto da VWAP"),
    ("near_day_high_count", "perto da maxima do dia"),
    ("near_day_low_count", "perto da minima do dia"),
    ("near_previous_day_high_count", "perto da maxima anterior"),
    ("near_previous_day_low_count", "perto da minima anterior"),
    ("middle_of_range_count", "no meio do range"),
]


def _levels_table(context: dict[str, Any], decisions: list[dict[str, Any]]) -> str:
    final_levels = context.get("final_levels")
    source: dict[str, Any] | None
    if isinstance(final_levels, dict):
        source = final_levels
    else:
        source = next(
            (row for row in reversed(decisions) if "current_day_high_so_far" in row), None
        )
    if source is None:
        return "<p class=\"muted\">Nenhum nivel registrado.</p>"
    rows = [
        f"<tr><td>{escape(key)}</td><td>{escape(_level_value(source.get(key)))}</td></tr>"
        for key in _LEVEL_KEYS
    ]
    return (
        "<table><thead><tr><th>level</th><th>value</th></tr></thead><tbody>"
        + "\n".join(rows)
        + "</tbody></table>"
    )


def _level_value(value: object) -> object:
    return "-" if value is None else value


def _proximity_table(context: dict[str, Any]) -> str:
    if not any(key in context for key, _ in _PROXIMITY_ROWS):
        return "<p class=\"muted\">Nenhuma proximidade registrada.</p>"
    rows = [
        f"<tr><td>{escape(label)}</td><td>{escape(context.get(key, 0))}</td></tr>"
        for key, label in _PROXIMITY_ROWS
    ]
    return (
        "<table><thead><tr><th>proximidade</th><th>decisoes</th></tr></thead><tbody>"
        + "\n".join(rows)
        + "</tbody></table>"
    )


def _reasons_table(reasons: object) -> str:
    if not isinstance(reasons, list) or not reasons:
        return "<p class=\"muted\">Nenhum motivo registrado.</p>"
    rows = [
        f"<tr><td>{escape(row.get('reason'))}</td><td>{escape(row.get('count'))}</td></tr>"
        for row in reasons
        if isinstance(row, dict)
    ]
    return (
        "<table><thead><tr><th>reason</th><th>count</th></tr></thead><tbody>"
        + "\n".join(rows)
        + "</tbody></table>"
    )


def _data_quality_section(data_quality: object) -> str:
    if not isinstance(data_quality, dict):
        return "<p class=\"muted\">Nenhuma auditoria de dados registrada.</p>"
    rows = []
    for key in [
        "quality_score",
        "gate_status",
        "override_used",
        "dataset_id",
        "dataset_sha256",
        "dataset_metadata_path",
    ]:
        if key in data_quality:
            rows.append(f"<tr><td>{escape(key)}</td><td>{escape(data_quality.get(key))}</td></tr>")
    for key in ["gate_reasons", "warnings", "errors"]:
        values = data_quality.get(key, [])
        if isinstance(values, list):
            value = "; ".join(str(item) for item in values)
        else:
            value = str(values)
        rows.append(f"<tr><td>{escape(key)}</td><td>{escape(value)}</td></tr>")
    return (
        "<table><thead><tr><th>metric</th><th>value</th></tr></thead><tbody>"
        + "\n".join(rows)
        + "</tbody></table>"
    )


def _strategy_doctrine_section(summary: dict[str, Any]) -> str:
    distribution = summary.get("doctrine_setup_distribution")
    if not isinstance(distribution, dict):
        return "<p class=\"muted\">Nenhuma metrica de doutrina registrada.</p>"
    rows = [
        f"<tr><td>{escape(setup_type)}</td><td>{escape(count)}</td></tr>"
        for setup_type, count in distribution.items()
    ]
    return (
        "<table><thead><tr><th>doctrine_setup_type</th><th>count</th></tr></thead><tbody>"
        + "\n".join(rows)
        + "</tbody></table>"
    )


def _trades_table(trades: list[dict[str, Any]]) -> str:
    if not trades:
        return "<p class=\"muted\">Nenhum trade registrado nesta run.</p>"
    columns = ["entry_time", "exit_time", "direction", "setup_type", "contracts", "pnl"]
    body = []
    for trade in trades:
        cells = "".join(f"<td>{escape(trade.get(column))}</td>" for column in columns)
        body.append(f"<tr>{cells}</tr>")
    header = "".join(f"<th>{escape(column)}</th>" for column in columns)
    return f"<table><thead><tr>{header}</tr></thead><tbody>{''.join(body)}</tbody></table>"

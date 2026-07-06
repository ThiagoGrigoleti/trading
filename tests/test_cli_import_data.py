from pathlib import Path

from typer.testing import CliRunner

from market_copilot.cli import app


def test_cli_import_data_works_with_profit_fixture(
    tmp_path: Path, monkeypatch
) -> None:
    source = tmp_path / "profit.csv"
    source.write_text(
        "Data,Hora,Abertura,Maxima,Minima,Fechamento,Volume\n"
        "01/07/2026,09:00:00,120000,120100,119900,120050,1000\n",
        encoding="utf-8",
    )
    output = tmp_path / "imported" / "win_5m_profit.csv"
    catalog = tmp_path / "catalog" / "datasets.json"
    monkeypatch.setenv("MARKET_COPILOT_CATALOG_PATH", str(catalog))

    result = CliRunner().invoke(
        app,
        [
            "import-data",
            "--input",
            str(source),
            "--output",
            str(output),
            "--format",
            "profit",
            "--symbol",
            "WIN",
            "--timeframe",
            "5m",
            "--timezone",
            "America/Sao_Paulo",
        ],
    )

    assert result.exit_code == 0
    assert output.exists()
    assert output.with_suffix(".metadata.json").exists()
    assert catalog.exists()

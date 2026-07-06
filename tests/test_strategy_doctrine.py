from pathlib import Path

from market_copilot.strategy_doctrine.doctrine import get_setup_definitions
from market_copilot.strategy_doctrine.vocabulary import ALLOWED_SETUP_TYPES


def test_all_setup_definitions_are_allowed() -> None:
    definitions = get_setup_definitions()

    assert {definition.setup_type for definition in definitions} == set(ALLOWED_SETUP_TYPES)


def test_doctrine_docs_exist() -> None:
    required_docs = [
        Path("docs/strategy_doctrine.md"),
        Path("docs/setup_definitions.md"),
        Path("docs/forbidden_concepts.md"),
        Path("docs/signal_quality.md"),
    ]

    for path in required_docs:
        assert path.exists(), f"Missing doctrine doc: {path}"
        content = path.read_text(encoding="utf-8")
        assert "WAIT" in content

    doctrine = Path("docs/strategy_doctrine.md").read_text(encoding="utf-8")
    assert "Qualidade do sinal e mais importante que quantidade." in doctrine
    assert "Nenhum sinal e melhor do que um sinal ruim." in doctrine
    assert "Na duvida, WAIT." in doctrine


def test_setup_definitions_cover_required_sections() -> None:
    document = Path("docs/setup_definitions.md").read_text(encoding="utf-8")

    for setup_type in ALLOWED_SETUP_TYPES:
        assert f"## {setup_type}" in document
    for section in [
        "Descricao",
        "Contexto necessario",
        "Condicoes minimas",
        "Candle de sinal aceitavel",
        "Invalidacao",
        "Quando virar WAIT",
        "Quando virar INVALID",
        "Campos de MarketContext relevantes",
        "Exemplos de reasons permitidas",
    ]:
        assert section in document

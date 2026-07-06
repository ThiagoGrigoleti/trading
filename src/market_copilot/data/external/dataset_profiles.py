from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExternalDatasetProfile:
    id: str
    provider: str
    description: str
    slug: str | None
    url: str | None
    expected_market: str
    expected_timeframe: str
    is_primary_for_win: bool | str
    notes: str
    importer_hint: str
    requires_auth: bool
    recommended_use: str


PROFILES: tuple[ExternalDatasetProfile, ...] = (
    ExternalDatasetProfile(
        id="kaggle_win_mini_index",
        provider="kaggle",
        description="Mini Index Futures (WIN) Dataset",
        slug="rafaelgeder/mini-index-futures-win-dataset",
        url=None,
        expected_market="WIN",
        expected_timeframe="unknown",
        is_primary_for_win=True,
        notes=(
            "Melhor candidato publico para WIN; precisa validar granularidade "
            "e colunas antes de replay/backtest."
        ),
        importer_hint="auto",
        requires_auth=True,
        recommended_use="Validar o pipeline com possivel dado WIN publico via Kaggle.",
    ),
    ExternalDatasetProfile(
        id="kaggle_ibovespa_futures",
        provider="kaggle",
        description="IBOVESPA Futures Contracts",
        slug="brunotavares/ibovespa-emini-future-contracts",
        url=None,
        expected_market="WIN/IND",
        expected_timeframe="varied",
        is_primary_for_win="maybe",
        notes="Formato pode variar; usar importer explicito e Data Quality Gate.",
        importer_hint="auto",
        requires_auth=True,
        recommended_use="Explorar contratos futuros de indice brasileiro com gate rigoroso.",
    ),
    ExternalDatasetProfile(
        id="kaggle_sp500_nasdaq_5m",
        provider="kaggle",
        description="S&P 500 and NASDAQ 100 5-minute data",
        slug="salaheddineelkhirani/5-year-data-for-s-and-p-500-and-nasdaq-100",
        url=None,
        expected_market="SPX/NDX proxy",
        expected_timeframe="5m",
        is_primary_for_win=False,
        notes="Proxy tecnico; nao valida comportamento especifico de WIN/B3.",
        importer_hint="auto",
        requires_auth=True,
        recommended_use="Testar replay/backtest/MarketContext em dados 5m de indice.",
    ),
    ExternalDatasetProfile(
        id="histdata_fx_indices_1m",
        provider="histdata",
        description="HistData / FX-1-Minute-Data compatible CSV",
        slug=None,
        url=None,
        expected_market="FX/index proxy",
        expected_timeframe="1m",
        is_primary_for_win=False,
        notes="Proxy intraday realista; nao substitui B3/WIN.",
        importer_hint="histdata",
        requires_auth=False,
        recommended_use="Testar dados intraday 1m e resample para 5m sem MT5/Profit.",
    ),
)


def list_dataset_profiles() -> list[ExternalDatasetProfile]:
    return list(PROFILES)


def get_dataset_profile(profile_id: str) -> ExternalDatasetProfile:
    for profile in PROFILES:
        if profile.id == profile_id:
            return profile
    valid = ", ".join(profile.id for profile in PROFILES)
    raise ValueError(f"Unknown external dataset profile: {profile_id}. Valid profiles: {valid}")

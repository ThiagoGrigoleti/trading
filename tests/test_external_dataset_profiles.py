from typer.testing import CliRunner

from market_copilot.cli import app
from market_copilot.data.external.dataset_profiles import (
    get_dataset_profile,
    list_dataset_profiles,
)


def test_external_profiles_include_expected_sources() -> None:
    profiles = list_dataset_profiles()
    profile_ids = {profile.id for profile in profiles}

    assert {
        "kaggle_win_mini_index",
        "kaggle_ibovespa_futures",
        "kaggle_sp500_nasdaq_5m",
        "histdata_fx_indices_1m",
    }.issubset(profile_ids)

    win_profile = get_dataset_profile("kaggle_win_mini_index")
    assert win_profile.provider == "kaggle"
    assert win_profile.slug == "rafaelgeder/mini-index-futures-win-dataset"
    assert win_profile.requires_auth is True
    assert win_profile.is_primary_for_win is True


def test_cli_external_list_profiles_shows_ids() -> None:
    result = CliRunner().invoke(app, ["external", "list-profiles"])

    assert result.exit_code == 0
    assert "kaggle_win_mini_index" in result.stdout
    assert "histdata_fx_indices_1m" in result.stdout

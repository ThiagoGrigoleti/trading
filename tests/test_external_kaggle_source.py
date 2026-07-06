from pathlib import Path
from typing import Any

import pytest

from market_copilot.data.external.kaggle_source import (
    KaggleConfigurationError,
    KaggleExternalSource,
)


def test_kaggle_source_missing_dependency_raises_friendly_error(monkeypatch) -> None:
    def fake_import_module(name: str) -> Any:
        if name == "kaggle.api.kaggle_api_extended":
            raise ModuleNotFoundError("No module named 'kaggle'")
        raise AssertionError(name)

    monkeypatch.setattr("importlib.import_module", fake_import_module)

    with pytest.raises(KaggleConfigurationError, match=r"pip install -e .*\[kaggle\]"):
        KaggleExternalSource()


def test_kaggle_source_with_fake_api_returns_csv_candidates(tmp_path: Path) -> None:
    class FakeApi:
        def authenticate(self) -> None:
            self.authenticated = True

        def dataset_download_files(
            self, dataset: str, path: str, unzip: bool, quiet: bool
        ) -> None:
            assert dataset == "rafaelgeder/mini-index-futures-win-dataset"
            assert unzip is True
            assert quiet is False
            output_dir = Path(path)
            output_dir.mkdir(parents=True, exist_ok=True)
            (output_dir / "prices.csv").write_text(
                "timestamp,open,high,low,close,volume\n"
                "2026-07-01T09:00:00-03:00,1,2,0.5,1.5,10\n",
                encoding="utf-8",
            )
            (output_dir / "readme.txt").write_text("not data", encoding="utf-8")

    api = FakeApi()
    source = KaggleExternalSource(api=api)

    result = source.fetch("kaggle_win_mini_index", output_dir=tmp_path)

    assert api.authenticated is True
    assert result.profile_id == "kaggle_win_mini_index"
    assert result.download_dir == tmp_path / "kaggle_win_mini_index"
    assert result.csv_files == [tmp_path / "kaggle_win_mini_index" / "prices.csv"]


def test_kaggle_source_extracts_zip_files_from_fake_api(tmp_path: Path) -> None:
    import zipfile

    class FakeApi:
        def authenticate(self) -> None:
            pass

        def dataset_download_files(
            self, dataset: str, path: str, unzip: bool, quiet: bool
        ) -> None:
            archive = Path(path) / "dataset.zip"
            Path(path).mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(archive, "w") as handle:
                handle.writestr(
                    "nested/prices.csv",
                    "timestamp,open,high,low,close,volume\n"
                    "2026-07-01T09:00:00-03:00,1,2,0.5,1.5,10\n",
                )

    result = KaggleExternalSource(api=FakeApi()).fetch(
        "kaggle_win_mini_index", output_dir=tmp_path
    )

    assert result.csv_files == [tmp_path / "kaggle_win_mini_index" / "nested" / "prices.csv"]

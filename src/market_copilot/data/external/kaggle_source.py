from __future__ import annotations

import importlib
import os
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from market_copilot.data.external.dataset_profiles import get_dataset_profile


class KaggleConfigurationError(RuntimeError):
    """Raised when optional Kaggle support is unavailable or unconfigured."""


@dataclass(frozen=True)
class KaggleFetchResult:
    profile_id: str
    slug: str
    download_dir: Path
    csv_files: list[Path]
    all_files: list[Path]


class KaggleExternalSource:
    def __init__(self, api: Any | None = None) -> None:
        self.api = api if api is not None else self._load_default_api()

    def fetch(self, profile_id: str, *, output_dir: Path | str) -> KaggleFetchResult:
        profile = get_dataset_profile(profile_id)
        if profile.provider != "kaggle" or not profile.slug:
            raise ValueError(f"Profile is not a Kaggle dataset: {profile_id}")

        download_dir = Path(output_dir) / profile.id
        download_dir.mkdir(parents=True, exist_ok=True)
        if hasattr(self.api, "authenticate"):
            self.api.authenticate()
        self._download_dataset(profile.slug, download_dir)
        self._extract_archives(download_dir)
        csv_files = sorted(download_dir.rglob("*.csv"))
        all_files = sorted(path for path in download_dir.rglob("*") if path.is_file())
        return KaggleFetchResult(
            profile_id=profile.id,
            slug=profile.slug,
            download_dir=download_dir,
            csv_files=csv_files,
            all_files=all_files,
        )

    @staticmethod
    def _load_default_api() -> Any:
        try:
            module = importlib.import_module("kaggle.api.kaggle_api_extended")
        except ModuleNotFoundError as exc:
            raise KaggleConfigurationError(
                'Kaggle support is optional. Install it with: pip install -e ".[kaggle]"'
            ) from exc

        if not _kaggle_credentials_configured():
            raise KaggleConfigurationError(
                "Kaggle credentials not found. Put kaggle.json in ~/.kaggle/kaggle.json "
                "or set KAGGLE_CONFIG_DIR before running external fetch."
            )
        return module.KaggleApi()

    def _download_dataset(self, slug: str, download_dir: Path) -> None:
        try:
            self.api.dataset_download_files(
                slug,
                path=str(download_dir),
                unzip=True,
                quiet=False,
            )
        except TypeError:
            self.api.dataset_download_files(slug, path=str(download_dir), unzip=True)

    @staticmethod
    def _extract_archives(download_dir: Path) -> None:
        for archive in sorted(download_dir.rglob("*.zip")):
            with zipfile.ZipFile(archive) as handle:
                handle.extractall(archive.parent)


def _kaggle_credentials_configured() -> bool:
    config_dir = os.environ.get("KAGGLE_CONFIG_DIR")
    candidates = []
    if config_dir:
        candidates.append(Path(config_dir) / "kaggle.json")
    candidates.append(Path.home() / ".kaggle" / "kaggle.json")
    return any(path.exists() for path in candidates)

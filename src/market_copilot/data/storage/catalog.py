from __future__ import annotations

import json
import os
from hashlib import sha256
from pathlib import Path
from typing import Any

from market_copilot.data.storage.metadata import DatasetMetadata


class DatasetCatalog:
    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path or default_catalog_path())

    def register_dataset(self, metadata: DatasetMetadata | dict[str, Any]) -> dict[str, Any]:
        entry = metadata.to_dict() if isinstance(metadata, DatasetMetadata) else dict(metadata)
        entry["id"] = dataset_id(entry)
        datasets = self.list_datasets()
        datasets = [
            dataset
            for dataset in datasets
            if dataset.get("path") != entry.get("path") and dataset.get("id") != entry.get("id")
        ]
        datasets.append(entry)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(datasets, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return entry

    def list_datasets(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        return [_with_dataset_id(dict(row)) for row in raw]

    def get_dataset(self, dataset_id_value: str) -> dict[str, Any] | None:
        for dataset in self.list_datasets():
            if dataset.get("id") == dataset_id_value:
                return dataset
        return None

    def find_dataset(
        self,
        *,
        symbol: str | None = None,
        timeframe: str | None = None,
        source: str | None = None,
    ) -> list[dict[str, Any]]:
        datasets = self.list_datasets()
        if symbol is not None:
            datasets = [row for row in datasets if row.get("symbol") == symbol]
        if timeframe is not None:
            datasets = [row for row in datasets if row.get("timeframe") == timeframe]
        if source is not None:
            datasets = [row for row in datasets if row.get("source") == source]
        return datasets


def dataset_id(metadata: dict[str, Any]) -> str:
    symbol = _id_part(metadata.get("symbol", "UNKNOWN"))
    timeframe = _id_part(metadata.get("timeframe", "unknown"))
    source = _id_part(metadata.get("source", "unknown"))
    digest = str(metadata.get("sha256") or _fallback_digest(metadata))[:8]
    return f"{symbol}_{timeframe}_{source}_{digest}"


def default_catalog_path() -> Path:
    return Path(os.environ.get("MARKET_COPILOT_CATALOG_PATH", "data/catalog/datasets.json"))


def register_dataset(metadata: DatasetMetadata | dict[str, Any]) -> dict[str, Any]:
    return DatasetCatalog().register_dataset(metadata)


def list_datasets() -> list[dict[str, Any]]:
    return DatasetCatalog().list_datasets()


def get_dataset(dataset_id_value: str) -> dict[str, Any] | None:
    return DatasetCatalog().get_dataset(dataset_id_value)


def find_dataset(
    *, symbol: str | None = None, timeframe: str | None = None, source: str | None = None
) -> list[dict[str, Any]]:
    return DatasetCatalog().find_dataset(symbol=symbol, timeframe=timeframe, source=source)


def _with_dataset_id(entry: dict[str, Any]) -> dict[str, Any]:
    if not entry.get("id"):
        entry["id"] = dataset_id(entry)
    return entry


def _fallback_digest(metadata: dict[str, Any]) -> str:
    raw = "|".join(
        str(metadata.get(key, ""))
        for key in ["symbol", "timeframe", "source", "path", "first_timestamp", "last_timestamp"]
    )
    return sha256(raw.encode("utf-8")).hexdigest()


def _id_part(value: object) -> str:
    text = str(value).strip().replace(" ", "-")
    return text or "unknown"

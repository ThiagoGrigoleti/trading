from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class DatasetMetadata:
    symbol: str
    timeframe: str
    source: str
    start: str | None
    end: str | None
    timezone: str
    rows: int
    first_timestamp: str | None
    last_timestamp: str | None
    created_at: str
    command_used: str | None
    quality_score: int
    warnings: list[str]
    errors: list[str]
    sha256: str
    path: str
    metadata_path: str
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

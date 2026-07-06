from pathlib import Path
from typing import Any

import yaml

from market_copilot.config.settings import AppConfig


def load_app_config(path: Path | str) -> AppConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as handle:
        raw: dict[str, Any] = yaml.safe_load(handle) or {}
    return AppConfig.model_validate(raw)

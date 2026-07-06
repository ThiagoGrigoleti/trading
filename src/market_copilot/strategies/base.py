from typing import Protocol

import pandas as pd

from market_copilot.core.models import ChecklistResult


class Strategy(Protocol):
    def evaluate(self, frame: pd.DataFrame) -> ChecklistResult:
        """Evaluate all candles visible up to the current decision point."""

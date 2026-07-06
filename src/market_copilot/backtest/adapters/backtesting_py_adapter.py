class BacktestingPyAdapter:
    """Placeholder for a future backtesting.py integration."""

    engine_name = "backtesting.py"

    def is_available(self) -> bool:
        try:
            import backtesting  # noqa: F401
        except ImportError:
            return False
        return True

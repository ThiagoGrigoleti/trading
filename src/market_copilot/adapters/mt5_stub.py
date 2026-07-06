class MetaTrader5Stub:
    """Future adapter placeholder. It does not connect to MT5."""

    def connect(self) -> None:
        raise NotImplementedError("MT5 integration is intentionally not implemented yet")

    def fetch_ohlcv(self) -> None:
        raise NotImplementedError("MT5 data collection is a future read-only adapter")

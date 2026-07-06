class BrokerStub:
    """Broker placeholder that refuses live execution."""

    def place_order(self, *args: object, **kwargs: object) -> None:
        raise NotImplementedError("Real order execution is out of scope for this version")

import math


def calculate_contracts(
    *,
    capital: float,
    max_risk_per_trade_pct: float,
    stop_points: float,
    point_value: float,
    min_contracts: int,
    max_contracts: int,
) -> int:
    if stop_points <= 0 or point_value <= 0:
        return 0

    risk_budget = capital * (max_risk_per_trade_pct / 100)
    risk_per_contract = stop_points * point_value
    raw_contracts = math.floor(risk_budget / risk_per_contract)
    if raw_contracts < min_contracts:
        return 0
    return min(raw_contracts, max_contracts)

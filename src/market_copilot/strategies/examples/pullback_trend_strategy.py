from market_copilot.config.settings import RiskConfig, StrategyConfig
from market_copilot.strategies.price_action_checklist import PriceActionChecklist


def build_pullback_trend_strategy(
    risk: RiskConfig, strategy: StrategyConfig
) -> PriceActionChecklist:
    return PriceActionChecklist(risk, strategy)

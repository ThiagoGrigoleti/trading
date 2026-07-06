from market_copilot.core.models import ChecklistResult


def build_context_prompt(symbol: str, timeframe: str, checklist: ChecklistResult) -> str:
    return (
        "You are evaluating a trading setup with only the candles already provided.\n"
        "Do not predict the future, invent news, or assume hidden data.\n"
        "Prefer no trade when the setup is unclear.\n"
        "Respond as structured JSON matching the agreed schema.\n\n"
        f"symbol: {symbol}\n"
        f"timeframe: {timeframe}\n"
        f"deterministic_checklist: {checklist.model_dump_json()}\n"
    )

"""Compute technical indicators from persisted daily bars only."""
from app.modules.technical.service import evaluate, get_bars

PERIODS = ("1D", "1W", "1M", "1Y")


def calculate_stock(symbol):
    bars = get_bars(symbol, "none")
    if bars is None or bars.empty:
        return 0
    results = [evaluate(symbol, period, data=bars) for period in PERIODS]
    return sum(item.get("status") == "success" for item in results)

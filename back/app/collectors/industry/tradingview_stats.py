"""Compatibility entry; canonical implementation: app.modules.market_analysis.tradingview_stats."""
import sys
from app.modules.market_analysis import tradingview_stats as _impl

sys.modules[__name__] = _impl

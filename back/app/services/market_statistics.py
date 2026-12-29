"""Compatibility entry; canonical implementation: app.modules.market_analysis.statistics."""
import sys
from app.modules.market_analysis import statistics as _impl

sys.modules[__name__] = _impl

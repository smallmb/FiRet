"""Compatibility entry; canonical implementation: app.modules.market_analysis.breadth."""
import sys
from app.modules.market_analysis import breadth as _impl

sys.modules[__name__] = _impl

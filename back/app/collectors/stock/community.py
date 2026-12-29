"""Compatibility entry; canonical implementation: app.modules.market_analysis.community."""
import sys
from app.modules.market_analysis import community as _impl

sys.modules[__name__] = _impl

"""Compatibility alias; implementation moved to app.collectors.market.intraday."""
import sys
from app.collectors.market import intraday as _impl

sys.modules[__name__] = _impl

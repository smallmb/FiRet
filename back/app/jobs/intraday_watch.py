"""Compatibility alias; implementation moved to app.collectors.market.watch."""
import sys
from app.collectors.market import watch as _impl

sys.modules[__name__] = _impl

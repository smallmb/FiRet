"""Compatibility alias; implementation moved to app.collectors.market.history."""
import sys
from app.collectors.market import history as _impl

sys.modules[__name__] = _impl

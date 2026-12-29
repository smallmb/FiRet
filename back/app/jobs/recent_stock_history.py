"""Compatibility alias; implementation moved to app.collectors.stock.recent_history."""
import sys
from app.collectors.stock import recent_history as _impl

sys.modules[__name__] = _impl

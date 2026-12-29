"""Compatibility alias; implementation moved to app.collectors.market.sync."""
import sys
from app.collectors.market import sync as _impl

sys.modules[__name__] = _impl

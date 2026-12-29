"""Compatibility alias; implementation moved to app.collectors.stock.community."""
import sys
from app.collectors.stock import community as _impl

sys.modules[__name__] = _impl

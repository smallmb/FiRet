"""Compatibility alias; implementation moved to app.collectors.stock.breadth."""
import sys
from app.collectors.stock import breadth as _impl

sys.modules[__name__] = _impl

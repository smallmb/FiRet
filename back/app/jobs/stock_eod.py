"""Compatibility alias; implementation moved to app.collectors.stock.eod."""
import sys
from app.collectors.stock import eod as _impl

sys.modules[__name__] = _impl

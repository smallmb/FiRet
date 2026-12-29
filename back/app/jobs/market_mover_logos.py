"""Compatibility alias; implementation moved to app.collectors.stock.logos."""
import sys
from app.collectors.stock import logos as _impl

sys.modules[__name__] = _impl

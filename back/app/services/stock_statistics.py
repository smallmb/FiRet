"""Compatibility entry; canonical implementation: app.modules.quotes.statistics."""
import sys
from app.modules.quotes import statistics as _impl

sys.modules[__name__] = _impl

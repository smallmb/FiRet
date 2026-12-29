"""Compatibility entry; canonical implementation: app.modules.quotes.intraday."""
import sys
from app.modules.quotes import intraday as _impl

sys.modules[__name__] = _impl

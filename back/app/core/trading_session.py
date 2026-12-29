"""Compatibility entry; canonical implementation: app.modules.quotes.trading_calendar."""
import sys
from app.modules.quotes import trading_calendar as _impl

sys.modules[__name__] = _impl

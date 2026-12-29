"""Compatibility entry; canonical implementation: app.modules.quotes.market_repository."""
import sys
from app.modules.quotes import market_repository as _impl

sys.modules[__name__] = _impl

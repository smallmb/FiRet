"""Compatibility entry; canonical implementation: app.modules.quotes.intraday_repository."""
import sys
from app.modules.quotes import intraday_repository as _impl

sys.modules[__name__] = _impl

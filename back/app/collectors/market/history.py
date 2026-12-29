"""Compatibility entry; canonical implementation: app.modules.quotes.history."""
import sys
from app.modules.quotes import history as _impl

sys.modules[__name__] = _impl

"""Compatibility entry; canonical implementation: app.modules.quotes.recent_history."""
import sys
from app.modules.quotes import recent_history as _impl

sys.modules[__name__] = _impl

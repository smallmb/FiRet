"""Compatibility entry; canonical implementation: app.modules.quotes.watch."""
import sys
from app.modules.quotes import watch as _impl

sys.modules[__name__] = _impl

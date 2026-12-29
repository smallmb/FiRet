"""Compatibility entry; canonical implementation: app.modules.quotes.sync."""
import sys
from app.modules.quotes import sync as _impl

sys.modules[__name__] = _impl

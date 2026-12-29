"""Compatibility entry; canonical implementation: app.modules.quotes.eod."""
import sys
from app.modules.quotes import eod as _impl

sys.modules[__name__] = _impl

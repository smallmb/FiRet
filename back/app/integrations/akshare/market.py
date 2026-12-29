"""Compatibility entry; canonical implementation: app.adapters.akshare.market."""
import sys
from app.adapters.akshare import market as _impl

sys.modules[__name__] = _impl

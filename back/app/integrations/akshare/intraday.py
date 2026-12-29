"""Compatibility entry; canonical implementation: app.adapters.akshare.intraday."""
import sys
from app.adapters.akshare import intraday as _impl

sys.modules[__name__] = _impl

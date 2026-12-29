"""Compatibility entry; canonical implementation: app.adapters.akshare.timestamped_quotes."""
import sys
from app.adapters.akshare import timestamped_quotes as _impl

sys.modules[__name__] = _impl

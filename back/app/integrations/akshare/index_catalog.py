"""Compatibility entry; canonical implementation: app.adapters.akshare.index_catalog."""
import sys
from app.adapters.akshare import index_catalog as _impl

sys.modules[__name__] = _impl

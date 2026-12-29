"""Compatibility entry; canonical implementation: app.adapters.akshare.client."""
import sys
from app.adapters.akshare import client as _impl

sys.modules[__name__] = _impl

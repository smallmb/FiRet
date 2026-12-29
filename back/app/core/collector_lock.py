"""Compatibility entry; canonical implementation: app.platform.collector_lock."""
import sys
from app.platform import collector_lock as _impl

sys.modules[__name__] = _impl

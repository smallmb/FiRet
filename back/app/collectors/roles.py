"""Compatibility entry; canonical implementation: app.platform.roles."""
import sys
from app.platform import roles as _impl

sys.modules[__name__] = _impl

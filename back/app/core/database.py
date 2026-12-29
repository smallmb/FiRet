"""Compatibility entry; canonical implementation: app.platform.database."""
import sys
from app.platform import database as _impl

sys.modules[__name__] = _impl

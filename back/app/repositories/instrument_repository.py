"""Compatibility entry; canonical implementation: app.modules.instruments.repository."""
import sys
from app.modules.instruments import repository as _impl

sys.modules[__name__] = _impl

"""Compatibility entry; canonical implementation: app.platform.monitoring."""
import sys
from app.platform import monitoring as _impl

sys.modules[__name__] = _impl

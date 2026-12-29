"""Compatibility entry; canonical implementation: app.platform.source_gate."""
import sys
from app.platform import source_gate as _impl

sys.modules[__name__] = _impl

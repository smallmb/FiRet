"""Compatibility entry; canonical implementation: app.modules.macro.collector."""
import sys
from app.modules.macro import collector as _impl

sys.modules[__name__] = _impl

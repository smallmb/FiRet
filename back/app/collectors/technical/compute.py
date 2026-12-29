"""Compatibility entry; canonical implementation: app.modules.technical.compute."""
import sys
from app.modules.technical import compute as _impl

sys.modules[__name__] = _impl

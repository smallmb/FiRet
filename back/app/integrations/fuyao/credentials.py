"""Compatibility entry; canonical implementation: app.adapters.fuyao.credentials."""
import sys
from app.adapters.fuyao import credentials as _impl

sys.modules[__name__] = _impl

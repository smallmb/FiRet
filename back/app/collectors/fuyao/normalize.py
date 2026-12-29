"""Compatibility entry; canonical implementation: app.adapters.fuyao.normalize."""
import sys
from app.adapters.fuyao import normalize as _impl

sys.modules[__name__] = _impl

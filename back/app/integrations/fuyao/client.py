"""Compatibility entry; canonical implementation: app.adapters.fuyao.client."""
import sys
from app.adapters.fuyao import client as _impl

sys.modules[__name__] = _impl

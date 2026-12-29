"""Compatibility entry; canonical implementation: app.entrypoints.api.fuyao_routes."""
import sys
from app.entrypoints.api import fuyao_routes as _impl

sys.modules[__name__] = _impl

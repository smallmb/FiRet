"""Compatibility entry; canonical implementation: app.entrypoints.api.intraday_routes."""
import sys
from app.entrypoints.api import intraday_routes as _impl

sys.modules[__name__] = _impl

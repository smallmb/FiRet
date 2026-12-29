"""Compatibility entry; canonical implementation: app.entrypoints.api.collector_routes."""
import sys
from app.entrypoints.api import collector_routes as _impl

sys.modules[__name__] = _impl

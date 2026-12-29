"""Compatibility entry; canonical implementation: app.entrypoints.api.business_routes."""
import sys
from app.entrypoints.api import business_routes as _impl

sys.modules[__name__] = _impl

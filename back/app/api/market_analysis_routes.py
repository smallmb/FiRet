"""Compatibility entry; canonical implementation: app.entrypoints.api.market_analysis_routes."""
import sys
from app.entrypoints.api import market_analysis_routes as _impl

sys.modules[__name__] = _impl

"""Compatibility module for the legacy market API and normalization helpers."""
import sys
from app.api import market_routes as _impl

sys.modules[__name__] = _impl

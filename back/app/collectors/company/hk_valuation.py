"""Compatibility entry; canonical implementation: app.modules.fundamentals.hk_valuation."""
import sys
from app.modules.fundamentals import hk_valuation as _impl

sys.modules[__name__] = _impl

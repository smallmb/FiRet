"""Compatibility alias; implementation moved to app.collectors.company.hk_valuation."""
import sys
from app.collectors.company import hk_valuation as _impl

sys.modules[__name__] = _impl

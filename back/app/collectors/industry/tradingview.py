"""Compatibility entry; canonical implementation: app.modules.classification.tradingview."""
import sys
from app.modules.classification import tradingview as _impl

sys.modules[__name__] = _impl

"""Compatibility entry; canonical implementation: app.modules.classification.constituents."""
import sys
from app.modules.classification import constituents as _impl

sys.modules[__name__] = _impl

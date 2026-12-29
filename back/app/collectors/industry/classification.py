"""Compatibility entry; canonical implementation: app.modules.classification.classification."""
import sys
from app.modules.classification import classification as _impl

sys.modules[__name__] = _impl

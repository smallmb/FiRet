"""Compatibility entry; canonical implementation: app.modules.technical.service."""
import sys
from app.modules.technical import service as _impl

sys.modules[__name__] = _impl

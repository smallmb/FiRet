"""Compatibility entry; canonical implementation: app.modules.instruments.logos."""
import sys
from app.modules.instruments import logos as _impl

sys.modules[__name__] = _impl

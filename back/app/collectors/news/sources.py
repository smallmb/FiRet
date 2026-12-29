"""Compatibility entry; canonical implementation: app.modules.news.sources."""
import sys
from app.modules.news import sources as _impl

sys.modules[__name__] = _impl

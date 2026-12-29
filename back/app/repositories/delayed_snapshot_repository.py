"""Compatibility entry; canonical implementation: app.modules.quotes.delayed_snapshot_repository."""
import sys
from app.modules.quotes import delayed_snapshot_repository as _impl

sys.modules[__name__] = _impl

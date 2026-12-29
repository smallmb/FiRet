"""Compatibility entry; canonical implementation: app.platform.task_queue."""
import sys
from app.platform import task_queue as _impl

sys.modules[__name__] = _impl

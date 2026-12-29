"""Compatibility entry; canonical implementation: app.platform.queue_worker."""
import sys
from app.platform import queue_worker as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

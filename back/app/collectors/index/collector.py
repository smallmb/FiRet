"""Compatibility entry; canonical implementation: app.entrypoints.workers.index."""
import sys
from app.entrypoints.workers import index as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

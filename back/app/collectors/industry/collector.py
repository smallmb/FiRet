"""Compatibility entry; canonical implementation: app.entrypoints.workers.industry."""
import sys
from app.entrypoints.workers import industry as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

"""Compatibility entry; canonical implementation: app.entrypoints.workers.fuyao."""
import sys
from app.entrypoints.workers import fuyao as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

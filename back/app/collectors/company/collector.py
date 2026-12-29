"""Compatibility entry; canonical implementation: app.entrypoints.workers.company."""
import sys
from app.entrypoints.workers import company as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

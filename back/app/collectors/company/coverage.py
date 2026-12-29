"""Compatibility entry; canonical implementation: app.modules.fundamentals.coverage."""
import sys
from app.modules.fundamentals import coverage as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

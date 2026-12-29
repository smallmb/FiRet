"""Compatibility entry; canonical implementation: app.modules.fundamentals.financials."""
import sys
from app.modules.fundamentals import financials as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

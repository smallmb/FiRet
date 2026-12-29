"""Compatibility alias; implementation moved to app.collectors.company.financials."""
import sys
from app.collectors.company import financials as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

"""Compatibility entry; canonical implementation: app.entrypoints.workers.market_scheduler."""
import sys
from app.entrypoints.workers import market_scheduler as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

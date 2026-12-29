"""Compatibility entry; canonical implementation: app.modules.quotes.delayed_snapshot."""
import sys
from app.modules.quotes import delayed_snapshot as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

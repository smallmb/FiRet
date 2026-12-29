"""Compatibility entry; canonical implementation: app.modules.news.collector."""
import sys
from app.modules.news import collector as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

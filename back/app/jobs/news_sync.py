"""Compatibility alias; implementation moved to app.collectors.news.collector."""
import sys
from app.collectors.news import collector as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

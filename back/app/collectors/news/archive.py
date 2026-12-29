"""Compatibility entry; canonical implementation: app.modules.news.archive."""
import sys
from app.modules.news import archive as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

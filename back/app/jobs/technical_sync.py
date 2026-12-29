"""Compatibility alias; implementation moved to app.collectors.technical.manual."""
import sys
from app.collectors.technical import manual as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

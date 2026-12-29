"""Compatibility entry; canonical implementation: app.modules.technical.manual."""
import sys
from app.modules.technical import manual as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

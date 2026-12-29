"""Compatibility entry; canonical implementation: app.modules.quotes.bulk_import."""
import sys
from app.modules.quotes import bulk_import as _impl

if __name__ == "__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__] = _impl

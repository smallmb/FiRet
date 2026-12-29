"""Legacy compatibility entry."""
import sys
from app.entrypoints.workers import queue_worker as _impl

if __name__=="__main__":
    raise SystemExit(_impl.main())
else:
    sys.modules[__name__]=_impl

"""Compatibility entry; canonical implementation: app.adapters.akshare.business."""
import sys
from app.adapters.akshare import business as _impl

sys.modules[__name__] = _impl

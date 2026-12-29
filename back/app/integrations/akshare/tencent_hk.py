"""Compatibility entry; canonical implementation: app.adapters.akshare.tencent_hk."""
import sys
from app.adapters.akshare import tencent_hk as _impl

sys.modules[__name__] = _impl

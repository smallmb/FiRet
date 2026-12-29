"""Legacy compatibility entry."""
import sys
from app.modules.data_sources import roles as _impl

sys.modules[__name__]=_impl

"""Legacy compatibility alias."""
import sys
from app.modules.quotes import snapshot_model as _impl
sys.modules[__name__]=_impl

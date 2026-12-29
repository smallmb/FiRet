"""Legacy compatibility alias."""
import sys
from app.platform import task_model as _impl
sys.modules[__name__]=_impl

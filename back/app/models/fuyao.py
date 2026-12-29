"""Legacy compatibility alias."""
import sys
from app.modules.data_sources import fuyao_models as _impl
sys.modules[__name__]=_impl

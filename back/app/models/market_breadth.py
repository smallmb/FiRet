"""Legacy compatibility alias."""
import sys
from app.modules.market_analysis import breadth_model as _impl
sys.modules[__name__]=_impl

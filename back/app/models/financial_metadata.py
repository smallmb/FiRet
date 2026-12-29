"""Legacy compatibility alias."""
import sys
from app.modules.fundamentals import financial_metadata as _impl
sys.modules[__name__]=_impl

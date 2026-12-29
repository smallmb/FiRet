"""Legacy migration/import compatibility: models defined exactly once in their owners."""
from app.platform.clock import _now_utc
from app.platform.sync_log_model import SyncLog
from app.modules.instruments.legacy_models import Security, MarketIndex
from app.modules.quotes.legacy_models import StockQuote, StockDailyBar, MarketIndexQuote, MarketIndexDailyBar, IntradayBar

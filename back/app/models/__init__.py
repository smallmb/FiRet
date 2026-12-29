"""数据库 ORM 模型。"""

from app.models.community_trends import CommunityTrend
from app.models.market_breadth import MarketBreadthSnapshot
from app.models.market import (
    IntradayBar,
    MarketIndex,
    MarketIndexDailyBar,
    MarketIndexQuote,
    Security,
    StockDailyBar,
    StockQuote,
    SyncLog,
)
from app.models.analytics_layers import (
    DailyValuation,
    FinancialMetricDefinition,
    FinancialMetricValue,
    FinancialReport,
    InstrumentDimension,
    NewsArticle,
    NewsInstrumentRelation,
    NewsSource,
)
from app.models.market_layers import (
    AStockDailyBar,
    AStockDimension,
    AStockIntradayBar,
    AStockQuote,
    HKIndexDailyBar,
    HKIndexDimension,
    HKIndexIntradayBar,
    HKIndexQuote,
    HKStockDailyBar,
    HKStockDimension,
    HKStockIntradayBar,
    HKStockQuote,
    MainlandIndexDailyBar,
    MainlandIndexDimension,
    MainlandIndexIntradayBar,
    MainlandIndexQuote,
)

__all__ = [
    "MarketBreadthSnapshot",
    "CommunityTrend",
    "DailyValuation",
    "FinancialMetricDefinition",
    "FinancialMetricValue",
    "FinancialReport",
    "InstrumentDimension",
    "NewsArticle",
    "NewsInstrumentRelation",
    "NewsSource",
    "IntradayBar",
    "AStockDailyBar",
    "AStockDimension",
    "AStockIntradayBar",
    "AStockQuote",
    "HKIndexDailyBar",
    "HKIndexDimension",
    "HKIndexIntradayBar",
    "HKIndexQuote",
    "HKStockDailyBar",
    "HKStockDimension",
    "HKStockIntradayBar",
    "HKStockQuote",
    "MarketIndex",
    "MarketIndexDailyBar",
    "MarketIndexQuote",
    "Security",
    "StockDailyBar",
    "StockQuote",
    "SyncLog",
    "MainlandIndexDailyBar",
    "MainlandIndexDimension",
    "MainlandIndexIntradayBar",
    "MainlandIndexQuote",
]

# Additional financial, ownership, technical, and sentiment models.
from app.models.business_extensions import CompanyProfile, ShareholderHolding, TechnicalIndicator, TechnicalRating, NewsSentiment
from app.models.market_data_extras import SecurityListing, DividendEvent

from app.models.collector_task import collector_task

from app.models import market_analysis

from app.models import delayed_snapshot

from app.models import fuyao

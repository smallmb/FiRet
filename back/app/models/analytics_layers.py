"""Legacy migration/import compatibility: models defined exactly once in their owners."""
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.fundamentals.models import FinancialReport, FinancialMetricDefinition, FinancialMetricValue, DailyValuation
from app.modules.news.models import NewsSource, NewsArticle, NewsInstrumentRelation

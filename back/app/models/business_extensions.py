"""Legacy migration/import compatibility: models defined exactly once in their owners."""
from app.modules.fundamentals.extensions import CompanyProfile, ShareholderHolding
from app.modules.technical.models import TechnicalIndicator, TechnicalRating
from app.modules.news.sentiment_model import NewsSentiment

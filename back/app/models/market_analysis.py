"""Legacy migration/import compatibility: models defined exactly once in their owners."""
from app.modules.classification.models import scheme, industry, membership, membership_history, mapping, index_member
from app.modules.market_analysis.models import daily, index_breadth
from app.modules.macro.models import indicator, observation
from app.platform.database import Base
metadata=Base.metadata
TABLES=(scheme,industry,membership,mapping,daily,indicator,observation)
INDEX_TABLES=(index_member,index_breadth)

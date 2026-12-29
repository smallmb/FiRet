"""Index stable news canonical key for cross-RSSHub-route deduplication."""
from alembic import op
revision="20261105_0007"
down_revision="20261105_0006"
branch_labels=None
depends_on=None

def upgrade():
    op.create_index("ix_news_article_global_dedupe_key","fact_news_article",["dedupe_key"],unique=False)

def downgrade():
    op.drop_index("ix_news_article_global_dedupe_key",table_name="fact_news_article")

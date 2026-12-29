"""补齐既有行业分类方案的市场范围和口径说明。"""

from alembic import op
import sqlalchemy as sa


revision = "20261125_0018"
down_revision = "20261125_0017"
branch_labels = None
depends_on = None


def upgrade():
    # 将当前采集器的两个来源方案标明市场范围和分类口径。
    op.execute(
        sa.text(
            """
            UPDATE dim_industry_scheme
            SET market_scope='CN', locale='zh-CN',
                methodology='上市公司资料中的行业字段；目录层级仅对唯一名称进行精确匹配'
            WHERE scheme_code='cninfo_profile'
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE dim_industry_scheme
            SET market_scope='HK', locale='zh-HK',
                methodology='东方财富公司资料中的行业字段'
            WHERE scheme_code='hk_em_profile'
            """
        )
    )


def downgrade():
    # 这两个字段在 0017 新增，回滚本迁移时恢复未赋值状态。
    op.execute(
        sa.text(
            """
            UPDATE dim_industry_scheme
            SET market_scope=NULL, locale=NULL, methodology=NULL
            WHERE scheme_code IN ('cninfo_profile', 'hk_em_profile')
            """
        )
    )

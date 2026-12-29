"""建立 TradingView 板块行业目录并回填当前股票归属。"""

from alembic import op
import sqlalchemy as sa


revision = "20261125_0020"
down_revision = "20261125_0019"
branch_labels = None
depends_on = None


# 按 TradingView 中国股票板块页的顺序初始化当前目录。
SECTORS = (
    ("能源矿产", 1, None),
    ("电子科技", 2, None),
    ("非耐用消费品", 3, None),
    ("制造业", 4, None),
    ("财务", 5, None),
    ("科技服务", 6, None),
    ("公用事业", 7, None),
    ("加工制造业", 8, None),
    ("非能源矿业", 9, None),
    ("运输", 10, None),
    ("配送服务", 11, None),
    ("健康科技", 12, None),
    ("耐用消费品", 13, None),
    ("工业服务", 14, None),
    ("商业服务", 15, None),
    ("消费者服务", 16, None),
    ("零售行业", 17, None),
    ("健康服务", 18, None),
    ("通讯", 19, None),
    ("其他", 20, "miscellaneous"),
)


def upgrade():
    # 单独保存 TradingView 中国股票分类体系的来源和页面口径。
    op.execute(
        sa.text(
            """
            INSERT INTO dim_industry_scheme
                (scheme_code, name, source, market_scope, taxonomy_version,
                 locale, methodology, source_url, last_synced_at, is_active)
            VALUES
                ('tradingview_cn', 'TradingView中国股票分类', 'TradingView', 'CN',
                 'current', 'zh-CN', 'TradingView中国股票页面的板块、行业和当前成分股归属',
                 'https://cn.tradingview.com/markets/stocks-china/sectorandindustry-sector/',
                 now(), TRUE)
            ON CONFLICT (scheme_code) DO UPDATE SET
                name=EXCLUDED.name, source=EXCLUDED.source,
                market_scope=EXCLUDED.market_scope,
                taxonomy_version=EXCLUDED.taxonomy_version,
                locale=EXCLUDED.locale, methodology=EXCLUDED.methodology,
                source_url=EXCLUDED.source_url, last_synced_at=EXCLUDED.last_synced_at,
                is_active=TRUE
            """
        )
    )

    # 先写入 20 个板块节点；“其他”没有本地 A 股成分时仍保留目录项。
    op.get_bind().execute(
        sa.text(
            """
            INSERT INTO dim_industry
                (scheme_code, name, node_type, source_code, description, display_order, is_active)
            VALUES
                ('tradingview_cn', :name, 'sector', :source_code, :description, :display_order, TRUE)
            ON CONFLICT (scheme_code, name) DO UPDATE SET
                node_type='sector', source_code=EXCLUDED.source_code,
                description=EXCLUDED.description, display_order=EXCLUDED.display_order,
                is_active=TRUE
            """
        ),
        [
            {
                "name": name,
                "source_code": source_code,
                "description": (
                    "壳公司、投资信托及缺少主要业务的公司；本地股票库当前没有对应成分股。"
                    if name == "其他"
                    else None
                ),
                "display_order": display_order,
            }
            for name, display_order, source_code in SECTORS
        ],
    )

    # 根据股票维表当前的 TradingView 归属建立板块下的行业节点。
    op.execute(
        sa.text(
            """
            INSERT INTO dim_industry
                (scheme_code, name, parent_id, node_type, is_active)
            SELECT DISTINCT
                'tradingview_cn', trim(stock.industry), sector.industry_id, 'industry', TRUE
            FROM dim_a_stock stock
            JOIN dim_industry sector
              ON sector.scheme_code='tradingview_cn'
             AND sector.node_type='sector'
             AND sector.name=trim(stock.sector)
            WHERE stock.is_active
              AND nullif(trim(stock.sector), '') IS NOT NULL
              AND nullif(trim(stock.industry), '') IS NOT NULL
            ON CONFLICT (scheme_code, name) DO UPDATE SET
                parent_id=EXCLUDED.parent_id, node_type='industry', is_active=TRUE
            """
        )
    )

    # 把当前 A 股归属关系规范化保存，前端列表不再依赖全市场实时聚合。
    op.execute(
        sa.text(
            """
            INSERT INTO rel_instrument_industry
                (instrument_id, scheme_code, industry_id, observed_at, source_api,
                 source_record_id, confidence, is_primary)
            SELECT
                instrument.instrument_id, 'tradingview_cn', industry.industry_id,
                now(), 'TradingView:sector_and_industry', stock.symbol, 1.0, TRUE
            FROM dim_a_stock stock
            JOIN dim_instrument instrument
              ON instrument.symbol=stock.symbol
             AND instrument.instrument_type='stock'
             AND instrument.market='CN'
            JOIN dim_industry sector
              ON sector.scheme_code='tradingview_cn'
             AND sector.node_type='sector'
             AND sector.name=trim(stock.sector)
            JOIN dim_industry industry
              ON industry.scheme_code='tradingview_cn'
             AND industry.is_active
             AND ((industry.node_type='industry' AND industry.parent_id=sector.industry_id
                   AND industry.name=trim(stock.industry))
               OR (industry.node_type='sector' AND industry.industry_id=sector.industry_id
                   AND nullif(trim(stock.industry), '') IS NULL))
            WHERE stock.is_active
              AND nullif(trim(stock.sector), '') IS NOT NULL
            ON CONFLICT (instrument_id, scheme_code) DO UPDATE SET
                industry_id=EXCLUDED.industry_id,
                observed_at=EXCLUDED.observed_at,
                source_api=EXCLUDED.source_api,
                source_record_id=EXCLUDED.source_record_id,
                confidence=EXCLUDED.confidence,
                is_primary=TRUE,
                valid_to=NULL
            """
        )
    )


def downgrade():
    # 只删除本迁移建立的 TradingView 关系和目录，不影响其他分类方案。
    op.execute(sa.text("DELETE FROM rel_instrument_industry WHERE scheme_code='tradingview_cn'"))
    op.execute(
        sa.text(
            """
            DELETE FROM rel_industry_mapping
            WHERE source_id IN (SELECT industry_id FROM dim_industry WHERE scheme_code='tradingview_cn')
               OR target_id IN (SELECT industry_id FROM dim_industry WHERE scheme_code='tradingview_cn')
            """
        )
    )
    op.execute(
        sa.text(
            """
            DELETE FROM hist_instrument_industry
            WHERE scheme_code='tradingview_cn'
            """
        )
    )
    op.execute(
        sa.text(
            """
            DELETE FROM fact_industry_daily
            WHERE industry_id IN (SELECT industry_id FROM dim_industry WHERE scheme_code='tradingview_cn')
            """
        )
    )
    op.execute(sa.text("DELETE FROM dim_industry WHERE scheme_code='tradingview_cn'"))
    op.execute(sa.text("DELETE FROM dim_industry_scheme WHERE scheme_code='tradingview_cn'"))

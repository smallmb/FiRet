"""Persist validated TradingView classification into the owned taxonomy."""
from __future__ import annotations
import asyncio,logging
from datetime import datetime,timezone
from sqlalchemy import text
from app.platform.database import get_engine
from app.modules.quotes.sync import _write_sync_log
from app.adapters.tradingview.classification import BASE_URL, SECTOR_ROOT, SCAN_ENDPOINT, SCHEME_CODE, SECTOR_PATH, INDUSTRY_PATH, MIN_SECTOR_COUNT, MIN_INDUSTRY_COUNT, MIN_MEMBER_COUNT, SCAN_CHUNK_SIZE, _unique_links, _english_name, _get_page, _scan_symbols, _collect_current_assignments
LOGGER=logging.getLogger("tradingview_classification")

def sync_tradingview_classification() -> dict[str, int | str]:
    """同步 TradingView 目录、A 股当前归属关系及兼容用名称字段。"""
    started = datetime.now(timezone.utc)
    category = "tradingview_classification_cn"
    try:
        assignments, sectors, industries, industry_count = asyncio.run(_collect_current_assignments())
        sector_count = len(sectors)
        with get_engine().connect() as connection:
            local_symbols = set(connection.scalars(text("SELECT symbol FROM dim_a_stock")))
        matched = [item for item in assignments if item["symbol"] in local_symbols]
        coverage = len(matched) / len(local_symbols) if local_symbols else 0
        if len(matched) < MIN_MEMBER_COUNT or coverage < 0.5:
            raise ValueError(f"TradingView与本地A股代码匹配率异常：{len(matched)}/{len(local_symbols)}")

        with get_engine().begin() as connection:
            # 仅在完整采集且覆盖率通过检查后刷新当前快照，避免网络异常导致误清空。
            connection.execute(text("UPDATE dim_a_stock SET sector=NULL, industry=NULL"))
            connection.execute(
                text("""
                    UPDATE dim_a_stock
                    SET sector=:sector, industry=:industry
                    WHERE symbol=:symbol
                """),
                matched,
            )
            # 把来源分类目录写入规范化维表，后续页面请求只读取目录和归属关系。
            connection.execute(
                text("""
                    INSERT INTO dim_industry_scheme
                        (scheme_code,name,source,market_scope,taxonomy_version,locale,
                         methodology,source_url,last_synced_at,is_active)
                    VALUES
                        (:scheme_code,'TradingView中国股票分类','TradingView','CN','current','zh-CN',
                         'TradingView中国股票页面的板块、行业和当前成分股归属',:source_url,now(),TRUE)
                    ON CONFLICT (scheme_code) DO UPDATE SET
                        name=EXCLUDED.name,source=EXCLUDED.source,market_scope=EXCLUDED.market_scope,
                        taxonomy_version=EXCLUDED.taxonomy_version,locale=EXCLUDED.locale,
                        methodology=EXCLUDED.methodology,source_url=EXCLUDED.source_url,
                        last_synced_at=EXCLUDED.last_synced_at,is_active=TRUE
                """),
                {"scheme_code": SCHEME_CODE, "source_url": SECTOR_ROOT},
            )
            connection.execute(
                text("""
                    UPDATE dim_industry SET is_active=FALSE
                    WHERE scheme_code=:scheme_code AND node_type IN ('sector','industry')
                """),
                {"scheme_code": SCHEME_CODE},
            )
            connection.execute(
                text("""
                    INSERT INTO dim_industry
                        (scheme_code,name,node_type,source_code,display_order,is_active)
                    VALUES
                        (:scheme_code,:name,'sector',:source_code,:display_order,TRUE)
                    ON CONFLICT (scheme_code,name) DO UPDATE SET
                        node_type='sector',source_code=EXCLUDED.source_code,
                        display_order=EXCLUDED.display_order,is_active=TRUE
                """),
                [
                    {"scheme_code": SCHEME_CODE, "name": sector["name"],
                     "source_code": sector["slug"], "display_order": index}
                    for index, sector in enumerate(sectors, start=1)
                ],
            )
            sector_ids = dict(connection.execute(
                text("""SELECT name,industry_id FROM dim_industry
                    WHERE scheme_code=:scheme_code AND node_type='sector'"""),
                {"scheme_code": SCHEME_CODE},
            ).all())
            industry_rows = []
            for index, industry in enumerate(industries, start=1):
                parent_id = sector_ids.get(industry.get("parent_sector"))
                if parent_id is None:
                    continue
                industry_rows.append({
                    "scheme_code": SCHEME_CODE,
                    "name": industry["name"],
                    "parent_id": parent_id,
                    "source_code": industry["slug"],
                    "display_order": index,
                })
            if industry_rows:
                connection.execute(
                    text("""
                        INSERT INTO dim_industry
                            (scheme_code,name,parent_id,node_type,source_code,display_order,is_active)
                        VALUES
                            (:scheme_code,:name,:parent_id,'industry',:source_code,:display_order,TRUE)
                        ON CONFLICT (scheme_code,name) DO UPDATE SET
                            parent_id=EXCLUDED.parent_id,node_type='industry',
                            source_code=EXCLUDED.source_code,display_order=EXCLUDED.display_order,
                            is_active=TRUE
                    """),
                    industry_rows,
                )
            # 仅替换 TradingView 方案的当前关系，其他分类来源继续保留。
            connection.execute(
                text("DELETE FROM rel_instrument_industry WHERE scheme_code=:scheme_code"),
                {"scheme_code": SCHEME_CODE},
            )
            connection.execute(text("""
                INSERT INTO rel_instrument_industry
                    (instrument_id,scheme_code,industry_id,observed_at,source_api,
                     source_record_id,confidence,is_primary)
                SELECT instrument.instrument_id,:scheme_code,industry.industry_id,
                       now(),'TradingView:sector_and_industry',stock.symbol,1.0,TRUE
                FROM dim_a_stock stock
                JOIN dim_instrument instrument
                  ON instrument.symbol=stock.symbol
                 AND instrument.instrument_type='stock'
                 AND instrument.market='CN'
                JOIN dim_industry sector
                  ON sector.scheme_code=:scheme_code
                 AND sector.node_type='sector'
                 AND sector.name=trim(stock.sector)
                 AND sector.is_active
                JOIN dim_industry industry
                  ON industry.scheme_code=:scheme_code
                 AND industry.is_active
                 AND ((industry.node_type='industry' AND industry.parent_id=sector.industry_id
                       AND industry.name=trim(stock.industry))
                   OR (industry.node_type='sector' AND industry.industry_id=sector.industry_id
                       AND nullif(trim(stock.industry),'') IS NULL))
                WHERE stock.is_active
                  AND nullif(trim(stock.sector),'') IS NOT NULL
                ON CONFLICT (instrument_id,scheme_code) DO UPDATE SET
                    industry_id=EXCLUDED.industry_id,observed_at=EXCLUDED.observed_at,
                    source_api=EXCLUDED.source_api,source_record_id=EXCLUDED.source_record_id,
                    confidence=EXCLUDED.confidence,is_primary=TRUE,valid_to=NULL
            """), {"scheme_code": SCHEME_CODE})

        message = (
            f"同步TradingView中国股票当前分类：{sector_count}个板块、{industry_count}个行业、"
            f"{len(assignments)}只来源成分股；本地匹配{len(matched)}/{len(local_symbols)}"
        )
        _write_sync_log(category, "success", started, len(matched), message)
        return {
            "status": "success",
            "sectors": sector_count,
            "industries": industry_count,
            "source_stocks": len(assignments),
            "matched_stocks": len(matched),
            "local_stocks": len(local_symbols),
        }
    except Exception as error:
        _write_sync_log(category, "failed", started, 0, type(error).__name__)
        LOGGER.exception("TradingView中国股票分类同步失败")
        return {"status": "failed", "error": type(error).__name__}

"""读取 TradingView 中国板块和行业公开统计页并保存分时段快照。"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import func, text
from sqlalchemy.dialects.postgresql import insert

from app.modules.quotes.sync import _write_sync_log
from app.modules.classification.tradingview import BASE_URL, SECTOR_ROOT
from app.platform.database import get_engine
from app.modules.quotes.trading_calendar import SHANGHAI, _calendar
from app.modules.market_analysis.models import daily


LOGGER = logging.getLogger("tradingview_industry_stats")
SCHEME_CODE = "tradingview_cn"
SECTOR_PATH_PREFIX = "/markets/stocks-china/sectorandindustry-sector/"
INDUSTRY_PATH_PREFIX = "/markets/stocks-china/sectorandindustry-industry/"
SECTOR_MINIMUM = 20
INDUSTRY_MINIMUM = 50
PAGE_HEADERS = {
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}
UNIT_MULTIPLIERS = {
    "T": Decimal("1000000000000"),
    "B": Decimal("1000000000"),
    "M": Decimal("1000000"),
    "K": Decimal("1000"),
}


def _source_code(url: str, prefix: str) -> str:
    """从 TradingView 分类页面链接中取得稳定 slug。"""
    path = urlsplit(url).path
    if not path.startswith(prefix):
        raise ValueError(f"TradingView分类链接路径异常：{path}")
    slug = path[len(prefix):].strip("/").split("/")[0]
    if not slug:
        raise ValueError(f"TradingView分类链接缺少代码：{path}")
    return slug


def _parse_number(value: str, *, percent: bool = False) -> Decimal | None:
    """解析 TradingView 使用的百分比及 T/B/M/K 缩写数值。"""
    normalized = value.replace("\u202f", " ").replace("\xa0", " ").replace("−", "-")
    normalized = normalized.replace(",", "").strip()
    match = re.search(r"[+-]?\d+(?:\.\d+)?", normalized)
    if not match:
        return None
    try:
        number = Decimal(match.group(0))
    except Exception:
        return None
    if percent:
        return number
    suffix = re.search(r"(?<=\d)\s*([TBMK])(?:\b|$)", normalized, flags=re.IGNORECASE)
    if suffix:
        number *= UNIT_MULTIPLIERS[suffix.group(1).upper()]
    return number


def _row_statistics(row, *, node_type: str, page_url: str) -> dict:
    """将一行页面统计转换为统一字段，并保留来源原文。"""
    cells = row.select("td")
    expected = 7 if node_type == "sector" else 6
    if len(cells) != expected:
        raise ValueError(f"TradingView{node_type}统计列数量异常：{len(cells)}")
    anchor = cells[0].select_one("a[href]")
    if not anchor:
        raise ValueError("TradingView分类统计行缺少分类链接")
    source_prefix = SECTOR_PATH_PREFIX if node_type == "sector" else INDUSTRY_PATH_PREFIX
    code = _source_code(urljoin(BASE_URL, anchor["href"]), source_prefix)
    raw = [cell.get_text(" ", strip=True) for cell in cells]
    values = {
        "source_code": code,
        "node_type": node_type,
        "name": raw[0],
        "market_cap": _parse_number(raw[1]),
        "dividend_yield_percent": _parse_number(raw[2], percent=True),
        "change_percent": _parse_number(raw[3], percent=True),
        "volume": _parse_number(raw[4]),
        "member_count": int(_parse_number(raw[6 if node_type == "sector" else 5]) or 0),
        "industry_count": int(_parse_number(raw[5]) or 0) if node_type == "sector" else None,
        "currency": "CNY" if "CNY" in raw[1] else None,
        "volume_unit": "股",
        "source_api": page_url,
        "payload": {"source_code": code, "name": raw[0], "display_values": raw},
    }
    if values["market_cap"] is None or values["change_percent"] is None:
        raise ValueError(f"TradingView分类统计缺少核心数值：{code}")
    return values


async def _get_html(client: httpx.AsyncClient, url: str) -> str:
    """带有限重试地读取 TradingView 公开页面。"""
    last_error = None
    for attempt in range(3):
        try:
            response = await client.get(url)
            response.raise_for_status()
            return response.text
        except httpx.HTTPError as error:
            last_error = error
            if attempt < 2:
                await asyncio.sleep(1 + attempt)
    if last_error:
        raise last_error
    raise RuntimeError("TradingView统计页面读取失败")


async def _collect_page_statistics() -> list[dict]:
    """读取总板块页和各板块行业页的完整概览统计。"""
    async with httpx.AsyncClient(timeout=35, follow_redirects=True, headers=PAGE_HEADERS) as client:
        root_html = await _get_html(client, SECTOR_ROOT)
        root = BeautifulSoup(root_html, "html.parser")
        sector_rows = root.select('tr[data-rowkey^="SECTOR_CN:"]')
        if len(sector_rows) < SECTOR_MINIMUM:
            raise ValueError(f"TradingView板块统计数量异常：{len(sector_rows)}")
        sectors = [_row_statistics(row, node_type="sector", page_url=SECTOR_ROOT) for row in sector_rows]
        sector_links = []
        for row in sector_rows:
            anchor = row.select_one("td a[href]")
            if not anchor:
                raise ValueError("TradingView板块统计行缺少行业目录链接")
            sector_links.append(urljoin(BASE_URL, anchor["href"].rstrip("/") + "/industries/"))

        semaphore = asyncio.Semaphore(5)

        async def collect_industries(url: str) -> list[dict]:
            """读取单个板块下所有行业的 TradingView 统计。"""
            async with semaphore:
                html = await _get_html(client, url)
            soup = BeautifulSoup(html, "html.parser")
            rows = soup.select('tr[data-rowkey^="INDUSTRY_CN:"]')
            return [
                _row_statistics(row, node_type="industry", page_url=url)
                for row in rows
            ]

        industry_groups = await asyncio.gather(*(collect_industries(url) for url in sector_links))

    industries = [item for group in industry_groups for item in group]
    sector_codes = [item["source_code"] for item in sectors]
    industry_codes = [item["source_code"] for item in industries]
    if len(set(sector_codes)) != len(sector_codes) or len(set(industry_codes)) != len(industry_codes):
        raise ValueError("TradingView统计页出现重复分类代码")
    if len(industries) < INDUSTRY_MINIMUM:
        raise ValueError(f"TradingView行业统计数量异常：{len(industries)}")
    return sectors + industries


def _ensure_session_is_complete(session_code: str, now: datetime) -> date | None:
    """确认当前中国股票交易日已经结束指定交易时段。"""
    if session_code not in {"AM", "PM"}:
        raise ValueError("session_code 只能是 AM 或 PM")
    local_now = now.astimezone(SHANGHAI)
    calendar = _calendar("CN")
    today = local_now.date().isoformat()
    if not calendar.is_session(today):
        return None
    session = calendar.date_to_session(today)
    if session_code == "AM":
        if not calendar.session_has_break(session):
            return None
        completed_at = calendar.session_break_start(session).to_pydatetime().astimezone(SHANGHAI)
        afternoon_open = calendar.session_break_end(session).to_pydatetime().astimezone(SHANGHAI)
        if local_now >= afternoon_open:
            return None
    else:
        completed_at = calendar.session_close(session).to_pydatetime().astimezone(SHANGHAI)
    if local_now < completed_at + timedelta(minutes=5):
        return None
    return local_now.date()


def sync_tradingview_industry_stats(
    session_code: str,
    *,
    now: datetime | None = None,
) -> dict[str, int | str]:
    """保存 TradingView 板块与行业的午盘或收盘统计快照。"""
    collected_at = now or datetime.now(timezone.utc)
    trade_date = _ensure_session_is_complete(session_code, collected_at)
    if trade_date is None:
        return {"status": "skipped", "reason": "当前不是交易日或对应时段尚未结束"}

    category = f"tradingview_stats_cn_{session_code.lower()}"
    started = datetime.now(timezone.utc)
    try:
        records = asyncio.run(_collect_page_statistics())
        sector_returns_by_name = {}
        try:
            # 交易时段结束后按本地行情和当前 TradingView 归属预计算板块月收益。
            from app.modules.market_analysis.statistics import snapshot

            current_snapshot = snapshot("CN", closing_only=session_code == "PM")
            sector_returns_by_name = {
                str(item["name"]).strip(): item.get("return_1m")
                for item in current_snapshot["sectors"]
                if item.get("name")
            }
        except Exception:
            LOGGER.exception("TradingView板块月收益预计算失败，将保留原有统计快照")

        with get_engine().connect() as connection:
            dimensions = connection.execute(
                text("""
                    SELECT industry_id,source_code,node_type,name
                    FROM dim_industry
                    WHERE scheme_code=:scheme_code AND is_active
                      AND node_type IN ('sector','industry')
                """),
                {"scheme_code": SCHEME_CODE},
            ).mappings().all()
            matched_counts = connection.execute(
                text("""
                    WITH counts AS (
                        SELECT node.source_code,COUNT(DISTINCT membership.instrument_id) AS matched_count
                        FROM rel_instrument_industry membership
                        JOIN dim_industry node ON node.industry_id=membership.industry_id
                        JOIN dim_instrument instrument ON instrument.instrument_id=membership.instrument_id
                          AND instrument.is_active AND instrument.market='CN'
                        WHERE membership.scheme_code=:scheme_code AND membership.valid_to IS NULL
                        GROUP BY node.source_code
                        UNION ALL
                        SELECT sector.source_code,COUNT(DISTINCT membership.instrument_id) AS matched_count
                        FROM rel_instrument_industry membership
                        JOIN dim_industry node ON node.industry_id=membership.industry_id
                          AND node.node_type='industry'
                        JOIN dim_industry sector ON sector.industry_id=node.parent_id
                        JOIN dim_instrument instrument ON instrument.instrument_id=membership.instrument_id
                          AND instrument.is_active AND instrument.market='CN'
                        WHERE membership.scheme_code=:scheme_code AND membership.valid_to IS NULL
                        GROUP BY sector.source_code
                    )
                    SELECT source_code,SUM(matched_count) AS matched_count
                    FROM counts GROUP BY source_code
                """),
                {"scheme_code": SCHEME_CODE},
            ).mappings().all()

        dimensions_by_key = {(row["node_type"], row["source_code"]): row for row in dimensions}
        counts_by_code = {row["source_code"]: int(row["matched_count"]) for row in matched_counts}
        source_keys = {(item["node_type"], item["source_code"]) for item in records}
        if len(dimensions) < SECTOR_MINIMUM + INDUSTRY_MINIMUM:
            raise ValueError(f"TradingView分类维表未完整就绪：{len(dimensions)}")
        missing = [key for key in dimensions_by_key if key not in source_keys]
        unexpected = [key for key in source_keys if key not in dimensions_by_key]
        if missing or unexpected:
            raise ValueError(f"TradingView页面与本地分类目录不一致：缺少{len(missing)}个，多出{len(unexpected)}个")

        fetched_at = datetime.now(timezone.utc)
        rows = []
        for item in records:
            dimension = dimensions_by_key[(item["node_type"], item["source_code"])]
            rows.append({
                "industry_id": dimension["industry_id"],
                "trade_date": trade_date,
                "session_code": session_code,
                "payload": {
                    **item["payload"],
                    "matched_stock_count": counts_by_code.get(item["source_code"], 0),
                },
                "computed_at": fetched_at,
                "currency": item["currency"],
                "volume_unit": item["volume_unit"],
                "market_cap": item["market_cap"],
                "dividend_yield_percent": item["dividend_yield_percent"],
                "change_percent": item["change_percent"],
                "volume": item["volume"],
                "performance_1m_percent": (
                    sector_returns_by_name.get(item["name"])
                    if item["node_type"] == "sector"
                    else None
                ),
                "member_count": item["member_count"],
                "industry_count": item["industry_count"],
                "data_as_of": fetched_at,
                "matched_stock_count": counts_by_code.get(item["source_code"], 0),
                "source_api": item["source_api"],
                "calculation_method": "TradingView中国股票公开概览页直接采集；板块1个月收益按本地行情及当前TradingView归属股票未复权等权计算；时段快照在下一次成功采集前持续展示。",
            })

        with get_engine().begin() as connection:
            statement = insert(daily).values(rows)
            update_columns = (
                "payload", "computed_at", "currency", "volume_unit", "market_cap",
                "dividend_yield_percent", "change_percent", "volume", "member_count",
                "performance_1m_percent", "matched_stock_count", "industry_count", "data_as_of", "source_api",
                "calculation_method",
            )
            update_values = {column: getattr(statement.excluded, column) for column in update_columns}
            update_values["performance_1m_percent"] = func.coalesce(
                statement.excluded.performance_1m_percent,
                daily.c.performance_1m_percent,
            )
            connection.execute(statement.on_conflict_do_update(
                index_elements=[daily.c.industry_id, daily.c.trade_date, daily.c.session_code],
                set_=update_values,
            ))

        result = {
            "status": "success",
            "trade_date": trade_date.isoformat(),
            "session_code": session_code,
            "sectors": sum(1 for row in records if row["node_type"] == "sector"),
            "industries": sum(1 for row in records if row["node_type"] == "industry"),
        }
        _write_sync_log(
            category,
            "success",
            started,
            len(records),
            f"TradingView页面统计快照：{result['sectors']}个板块、{result['industries']}个行业，{session_code}时段",
        )
        return result
    except Exception as error:
        _write_sync_log(category, "failed", started, 0, type(error).__name__)
        LOGGER.exception("TradingView中国股票分类统计采集失败")
        return {"status": "failed", "error": type(error).__name__, "session_code": session_code}

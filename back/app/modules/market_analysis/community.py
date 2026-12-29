"""采集 TradingView 公开社区趋势名单，不使用页面中的报价数值。"""

from datetime import datetime, timezone
import re

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import delete, select

from app.platform.database import get_session_factory
from app.modules.quotes.sync import _write_sync_log
from app.modules.market_analysis.community_model import CommunityTrend

SOURCE_URLS = {
    "CN": "https://cn.tradingview.com/markets/china/",
    "HKEX": "https://cn.tradingview.com/markets/hong-kong/",
}


def parse_community_trends(html: str, market: str) -> list[dict]:
    """从指定组件提取股票、名称和图标，保留来源名单顺序。"""
    soup = BeautifulSoup(html, "html.parser")
    widget = soup.select_one('[data-an-widget-id="trend-symbols"]')
    if widget is None:
        raise ValueError("公开页面缺少社区趋势组件")
    result = []
    for card in widget.select('[data-qa-id="ticker-card"]'):
        link = card.select_one('a[href^="/symbols/"]')
        match = re.fullmatch(r"/symbols/(SSE|SZSE|BSE|HKEX)-(\d{1,6})/", link.get("href", "")) if link else None
        name = card.select_one(".subTitle-ZX0qbvAP")
        image = card.select_one("img")
        if not match or not name or (match[1] == "HKEX") != (market == "HKEX"):
            continue
        if market == "CN" and len(match[2]) != 6:
            continue
        code = match[2].zfill(5) if market == "HKEX" else match[2]
        symbol = f"{match[1]}:{code}"
        if any(row["symbol"] == symbol for row in result):
            continue
        logo = image.get("src", "") if image else ""
        result.append({
            "market": market, "symbol": symbol, "name": name.get_text(strip=True),
            "position": len(result),
            "logo_url": logo if logo.startswith("https://s3-symbol-logo.tradingview.com/") else None,
        })
    if not result:
        raise ValueError("公开社区趋势名单为空")
    return result[:20]


async def sync_community_trends() -> dict[str, int]:
    """定期刷新公开名单，来源失败时保留最近一次成功名单及原时点。"""
    result = {}
    async with httpx.AsyncClient(timeout=25, follow_redirects=True) as client:
        for market, url in SOURCE_URLS.items():
            started = datetime.now(timezone.utc)
            try:
                response = await client.get(url)
                response.raise_for_status()
                rows = parse_community_trends(response.content.decode("utf-8"), market)
                now = datetime.now(timezone.utc)
                with get_session_factory()() as session, session.begin():
                    session.execute(delete(CommunityTrend).where(CommunityTrend.market == market))
                    session.add_all(CommunityTrend(**row, fetched_at=now) for row in rows)
                result[market] = len(rows)
                _write_sync_log(f"community:{market}", "success", started, len(rows), url)
            except Exception as error:
                result[market] = 0
                _write_sync_log(f"community:{market}", "failed", started, 0, str(error))
    return result


def get_community_trends(market: str) -> list[dict]:
    """按来源顺序读取名单，并把已预热图标映射为本地地址。"""
    from app.modules.instruments.logos import local_logo_urls

    with get_session_factory()() as session:
        rows = session.scalars(select(CommunityTrend).where(
            CommunityTrend.market == market,
        ).order_by(CommunityTrend.position)).all()
        logo_urls = local_logo_urls([row.symbol for row in rows])
        return [{"symbol": row.symbol, "name": row.name, "logo_url": logo_urls.get(row.symbol),
                 "position": row.position, "list_as_of": row.fetched_at} for row in rows]

"""采集 TradingView 中国股票板块与行业的当前归属。"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup



LOGGER = logging.getLogger("tradingview_classification")
BASE_URL = "https://cn.tradingview.com"
SECTOR_ROOT = f"{BASE_URL}/markets/stocks-china/sectorandindustry-sector/"
SCAN_ENDPOINT = "https://screener-facade.tradingview.com/screener-facade/api/v1/screener-table/scan"
SCHEME_CODE = "tradingview_cn"
SECTOR_PATH = re.compile(r"^/markets/stocks-china/sectorandindustry-sector/([a-z0-9-]+)/?$")
INDUSTRY_PATH = re.compile(r"^/markets/stocks-china/sectorandindustry-industry/([a-z0-9-]+)/?$")
MIN_SECTOR_COUNT = 10
MIN_INDUSTRY_COUNT = 50
MIN_MEMBER_COUNT = 1_000
SCAN_CHUNK_SIZE = 1_000


def _unique_links(html: str, pattern: re.Pattern, parent: str | None = None) -> list[dict[str, str]]:
    """从 TradingView 页面中提取去重后的板块或行业链接。"""
    soup = BeautifulSoup(html, "html.parser")
    found: dict[str, dict[str, str]] = {}
    for link in soup.select("a[href]"):
        path = urlsplit(link.get("href", "")).path
        match = pattern.fullmatch(path)
        name = link.get_text(" ", strip=True)
        if not match or not name:
            continue
        item = {"name": name, "url": urljoin(BASE_URL, path), "slug": match[1]}
        if parent:
            item["parent_sector"] = parent
        found.setdefault(path, item)
    return list(found.values())


async def _english_name(client: httpx.AsyncClient, page_url: str) -> str:
    """读取 TradingView 英文页面标题，作为页面扫描接口的准确筛选值。"""
    path = urlsplit(page_url).path
    url = urljoin("https://www.tradingview.com", path)
    html = await _get_page(client, url, headers={"Accept-Language": "en-US,en;q=0.9"})
    heading = BeautifulSoup(html, "html.parser").find("h1")
    name = heading.get_text(" ", strip=True) if heading else ""
    if not name:
        raise ValueError(f"TradingView英文分类页缺少标题：{path}")
    return name


async def _get_page(
    client: httpx.AsyncClient,
    url: str,
    *,
    headers: dict[str, str] | None = None,
) -> str:
    """请求公开行业页面，遇到短暂网络错误时最多重试三次。"""
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.text
        except httpx.HTTPError as error:
            last_error = error
            if attempt < 2:
                await asyncio.sleep(1.0 + attempt)
    if last_error:
        raise last_error
    raise RuntimeError("TradingView页面请求失败")


async def _scan_symbols(
    client: httpx.AsyncClient,
    *,
    table_id: str,
    division_parameter: str,
    division_value: str,
) -> list[str]:
    """通过页面自身使用的公开扫描端点分批读取分类下的全部证券代码。"""
    params = {
        "table_id": table_id,
        "version": "66",
        "columnset_id": "overview",
        "market": "china",
        division_parameter: division_value,
    }
    symbols: list[str] = []
    total_count: int | None = None
    offset = 0
    while total_count is None or offset < total_count:
        end = offset + SCAN_CHUNK_SIZE
        payload = {
            "lang": "zh",
            "range": [offset, end],
            "sort": {"sortBy": {"id": "MarketCap", "params": {}}, "sortOrder": "desc", "nullsFirst": False},
            "scanner_product_label": "markets-screener",
        }
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = await client.post(SCAN_ENDPOINT, params=params, json=payload)
                response.raise_for_status()
                result = response.json()
                total_count = int(result["totalCount"])
                batch = result.get("symbols")
                if not isinstance(batch, list):
                    raise ValueError("TradingView扫描结果缺少证券代码列表")
                if total_count and not batch:
                    raise ValueError("TradingView扫描结果页为空")
                symbols.extend(str(symbol) for symbol in batch)
                offset += len(batch)
                break
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
                last_error = error
                if attempt < 2:
                    await asyncio.sleep(1.0 + attempt)
        else:
            if last_error:
                raise last_error
            raise RuntimeError("TradingView扫描请求失败")

        if offset < end and offset < (total_count or 0):
            raise ValueError(f"TradingView扫描结果不完整：{division_value}")

    if total_count is None or len(symbols) != total_count:
        raise ValueError(f"TradingView扫描数量不一致：{division_value}")
    return symbols


async def _collect_current_assignments() -> tuple[list[dict[str, str | None]], list[dict[str, str]], list[dict[str, str]], int]:
    """完整读取板块、行业和行业成分页，全部成功后返回当前归属快照。"""
    headers = {
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept": "application/json, text/html",
        "Origin": BASE_URL,
        "Referer": SECTOR_ROOT,
    }
    async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers=headers) as client:
        sector_html = await _get_page(client, SECTOR_ROOT)
        sectors = _unique_links(sector_html, SECTOR_PATH)
        if len(sectors) < MIN_SECTOR_COUNT:
            raise ValueError(f"TradingView板块数量异常：{len(sectors)}")

        semaphore = asyncio.Semaphore(4)

        async def load_sector(
            sector: dict[str, str],
        ) -> tuple[dict[str, str], list[dict[str, str]], list[str]]:
            """读取单个板块下的行业目录和完整成分股。"""
            url = sector["url"].rstrip("/") + "/industries/"
            async with semaphore:
                html = await _get_page(client, url)
                english_name = await _english_name(client, sector["url"])
                symbols = await _scan_symbols(
                    client,
                    table_id="sector_and_industry.sectors_companies",
                    division_parameter="division_description",
                    division_value=english_name,
                )
            if not symbols:
                raise ValueError(f"TradingView板块成分为空：{sector['slug']}")
            return sector, _unique_links(html, INDUSTRY_PATH, sector["name"]), symbols

        sector_data = await asyncio.gather(*(load_sector(sector) for sector in sectors))
        industries_by_url: dict[str, dict[str, str]] = {}
        for _sector, industry_list, _symbols in sector_data:
            for industry in industry_list:
                industries_by_url.setdefault(industry["url"], industry)
        industries = list(industries_by_url.values())
        if len(industries) < MIN_INDUSTRY_COUNT:
            raise ValueError(f"TradingView行业数量异常：{len(industries)}")

        async def load_industry(industry: dict[str, str]) -> tuple[dict[str, str], list[str]]:
            """读取单个行业的完整证券成分代码。"""
            async with semaphore:
                english_name = await _english_name(client, industry["url"])
                symbols = await _scan_symbols(
                    client,
                    table_id="sector_and_industry.industries_companies",
                    division_parameter="division_type",
                    division_value=english_name,
                )
            return industry, symbols

        industry_data = await asyncio.gather(*(load_industry(industry) for industry in industries))
        empty_industries = [
            industry["slug"]
            for industry, symbols in industry_data
            if not symbols
        ]
        if empty_industries:
            raise ValueError("TradingView行业分类映射为空：" + ", ".join(empty_industries))

    assignments: dict[str, dict[str, str | None]] = {}
    conflicts: set[str] = set()

    def add_assignment(symbol: str, sector_name: str, industry_name: str | None) -> None:
        """合并板块和行业成分列表，并标记互相矛盾的当前归属。"""
        if not re.fullmatch(r"(SSE|SZSE|BSE):\d{6}", symbol):
            return
        item = assignments.setdefault(symbol, {"symbol": symbol, "sector": sector_name, "industry": None})
        if item["sector"] != sector_name or (industry_name and item["industry"] and item["industry"] != industry_name):
            conflicts.add(symbol)
            return
        if industry_name:
            item["industry"] = industry_name

    for sector, _industry_list, symbols in sector_data:
        for symbol in symbols:
            add_assignment(symbol, sector["name"], None)
    for industry, symbols in industry_data:
        for symbol in symbols:
            add_assignment(symbol, industry["parent_sector"], industry["name"])

    if conflicts:
        raise ValueError(f"TradingView成分股出现多重板块行业归属：{len(conflicts)}只")
    if len(assignments) < MIN_MEMBER_COUNT:
        raise ValueError(f"TradingView成分股数量异常：{len(assignments)}")
    if any(
        len(item["sector"]) > 120 or (item["industry"] is not None and len(item["industry"]) > 120)
        for item in assignments.values()
    ):
        raise ValueError("TradingView分类名称超过股票维度字段长度")
    return list(assignments.values()), sectors, industries, len(industries)

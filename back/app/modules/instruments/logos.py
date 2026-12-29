"""下载并预热 TradingView 股票图标，供本地 API 和前端复用。"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import threading
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.modules.quotes.sync import _write_sync_log

BACK_DIRECTORY = Path(__file__).resolve().parents[3]
LOGO_CACHE = BACK_DIRECTORY / "var" / "market_mover_logos.json"
LOGO_DIRECTORY = BACK_DIRECTORY / "var" / "market-logos"
MOVERS_PAGES = {
    "CN": (
        "https://cn.tradingview.com/markets/stocks-china/market-movers-gainers/",
        "https://cn.tradingview.com/markets/stocks-china/market-movers-losers/",
    ),
    "HKEX": (
        "https://cn.tradingview.com/markets/stocks-hong-kong/market-movers-gainers/",
        "https://cn.tradingview.com/markets/stocks-hong-kong/market-movers-losers/",
    ),
}
LOGO_ROUTE = "/api/v1/market/logos"
ALLOWED_IMAGE_TYPES = {
    "image/svg+xml": ("svg", "image/svg+xml"),
    "image/png": ("png", "image/png"),
    "image/jpeg": ("jpg", "image/jpeg"),
    "image/webp": ("webp", "image/webp"),
    "image/gif": ("gif", "image/gif"),
}
MAX_LOGO_BYTES = 2 * 1024 * 1024
_IMAGE_SUFFIXES = (".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif")
_CACHE_LOCK = threading.RLock()
_PREWARM_LOCK = threading.Lock()
_PREWARMING: set[str] = set()


def _symbol_parts(symbol: str) -> tuple[str, str, str] | None:
    """校验统一证券代码，并返回市场、交易所和代码。"""
    match = re.fullmatch(r"(SSE|SZSE|BSE|HKEX):(\d{1,6})", str(symbol).upper())
    if not match:
        return None
    exchange, code = match.groups()
    if exchange == "HKEX":
        if len(code) > 5:
            return None
        code = code.zfill(5)
        return "HKEX", exchange, code
    if len(code) != 6:
        return None
    return "CN", exchange, code


def _read_manifest() -> dict:
    """安全读取图标清单，缺失或损坏时使用空结构。"""
    try:
        payload = json.loads(LOGO_CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    for key in ("logos", "assets", "categories"):
        if not isinstance(payload.get(key), dict):
            payload[key] = {}
    return payload


def _write_manifest(payload: dict) -> None:
    """合并并原子更新图标索引，保留并发预热刚写入的单股记录。"""
    with _CACHE_LOCK:
        latest = _read_manifest()
        merged = {**latest, **payload}
        for key in ("logos", "assets"):
            merged[key] = {market: dict(items) for market, items in latest[key].items() if isinstance(items, dict)}
            for market, items in payload.get(key, {}).items():
                if isinstance(items, dict):
                    merged[key].setdefault(market, {}).update(items)
        merged["categories"] = {**latest["categories"], **payload.get("categories", {})}
        merged["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        LOGO_CACHE.parent.mkdir(parents=True, exist_ok=True)
        temp_path = LOGO_CACHE.with_name(f"{LOGO_CACHE.stem}.{threading.get_ident()}.tmp")
        temp_path.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
        temp_path.replace(LOGO_CACHE)


def _record_path(symbol: str, record: dict | None = None) -> Path | None:
    """只解析缓存目录内的图标文件，阻止清单路径越界。"""
    parts = _symbol_parts(symbol)
    if not parts:
        return None
    market, exchange, code = parts
    if isinstance(record, dict) and isinstance(record.get("path"), str):
        relative = Path(record["path"])
        if relative.is_absolute() or ".." in relative.parts:
            return None
        candidate = (LOGO_DIRECTORY / relative).resolve()
        root = LOGO_DIRECTORY.resolve()
        expected_directory = (LOGO_DIRECTORY / market / exchange).resolve()
        if root in candidate.parents and candidate.parent == expected_directory and candidate.name.startswith(f"{code}.") and candidate.is_file():
            return candidate
    directory = LOGO_DIRECTORY / market / exchange
    if not directory.is_dir():
        return None
    candidates = [path for path in directory.glob(f"{code}.*") if path.suffix.lower() in _IMAGE_SUFFIXES and path.is_file()]
    return max(candidates, key=lambda path: path.stat().st_mtime, default=None)


def local_logo_file(market: str, exchange: str, code: str) -> tuple[Path, str] | None:
    """按 API 路径查询缓存图标文件及其 MIME 类型。"""
    market, exchange, code = market.upper(), exchange.upper(), code.upper()
    if exchange not in {"SSE", "SZSE", "BSE", "HKEX"} or not re.fullmatch(r"\d{1,6}", code):
        return None
    symbol = f"{exchange}:{code}"
    parts = _symbol_parts(symbol)
    if not parts or parts[0] != market or parts[1] != exchange:
        return None
    payload = _read_manifest()
    record = payload.get("assets", {}).get(market, {}).get(f"{exchange}:{parts[2]}")
    path = _record_path(symbol, record)
    if path is None:
        return None
    mime_type = record.get("mime_type") if isinstance(record, dict) else None
    if not isinstance(mime_type, str) or not mime_type.startswith("image/"):
        mime_type = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}.get(path.suffix.lower(), "application/octet-stream")
    return path, mime_type


def local_logo_url(symbol: str) -> str | None:
    """只为本地已存在的图标生成同源地址。"""
    parts = _symbol_parts(symbol)
    if not parts or local_logo_file(*parts) is None:
        return None
    return f"{LOGO_ROUTE}/{'/'.join(parts)}"


def _cached_codes(market: str, exchange: str) -> set[str]:
    """以已落盘的图片为准，排除临时文件、目录和失效清单。"""
    try:
        with os.scandir(LOGO_DIRECTORY / market / exchange) as entries:
            return {
                entry.name.rsplit(".", 1)[0] for entry in entries
                if entry.name.lower().endswith(_IMAGE_SUFFIXES) and entry.is_file(follow_symlinks=False)
            }
    except OSError:
        return set()


def local_logo_urls(symbols: list[str]) -> dict[str, str]:
    """批量查询时每个交易所只扫描一次，避免千只成分股逐个查找缺失文件。"""
    available: dict[tuple[str, str], set[str]] = {}
    result = {}
    for symbol in dict.fromkeys(symbols):
        parts = _symbol_parts(symbol)
        if not parts:
            continue
        market, exchange, code = parts
        key = (market, exchange)
        if key not in available:
            available[key] = _cached_codes(market, exchange)
        if code in available[key]:
            result[symbol] = f"{LOGO_ROUTE}/{market}/{exchange}/{code}"
    return result


def with_local_logos(rows: list[dict]) -> list[dict]:
    """为当前页证券附加可用图标，不修改共享的行情快照。"""
    urls = local_logo_urls([row["symbol"] for row in rows])
    return [{**row, "logo_url": urls.get(row["symbol"])} for row in rows]


def parse_mover_logos(html: str, market: str) -> dict[str, str]:
    """从 TradingView 涨跌榜证券行读取代码和图标地址，不采集报价。"""
    soup = BeautifulSoup(html, "html.parser")
    logos = {}
    for link in soup.select('a[href^="/symbols/"]'):
        match = re.fullmatch(r"/symbols/(SSE|SZSE|BSE|HKEX)-(\d{1,6})/", link.get("href", ""))
        if not match or (match[1] == "HKEX") != (market == "HKEX"):
            continue
        if market == "CN" and len(match[2]) != 6:
            continue
        row = link.find_parent("tr")
        image = row.select_one('img[src*="s3-symbol-logo.tradingview.com"], img[data-src*="s3-symbol-logo.tradingview.com"]') if row else None
        if image is None:
            continue
        source = image.get("src") or image.get("data-src") or ""
        logo_url = urljoin("https://cn.tradingview.com", source)
        parsed = urlparse(logo_url)
        if parsed.scheme != "https" or parsed.netloc != "s3-symbol-logo.tradingview.com" or "/country/" in parsed.path:
            continue
        code = match[2].zfill(5) if market == "HKEX" else match[2]
        logos[f"{match[1]}:{code}"] = logo_url
    return logos


def parse_symbol_logo(html: str) -> str | None:
    """从单只证券页解析公司图标，用于后台补齐榜单没有覆盖的股票。"""
    soup = BeautifulSoup(html, "html.parser")
    preview = soup.select_one('meta[property="og:image"]')
    preview_url = preview.get("content", "") if preview else ""
    candidates = [preview_url] if preview_url else []
    candidates.extend(image.get("src") or image.get("data-src") or "" for image in soup.select('img[src*="s3-symbol-logo.tradingview.com"], img[data-src*="s3-symbol-logo.tradingview.com"]'))
    for source in candidates:
        logo_url = urljoin("https://cn.tradingview.com", source)
        parsed = urlparse(logo_url)
        if parsed.scheme != "https" or parsed.netloc != "s3-symbol-logo.tradingview.com":
            continue
        if any(part in parsed.path for part in ("/country/", "/source/")):
            continue
        if "--600.png" in logo_url:
            logo_url = logo_url.replace("--600.png", ".svg")
        elif "--big." in parsed.path or "--600." in parsed.path:
            continue
        return logo_url
    return None


def _image_type(content_type: str, data: bytes) -> tuple[str, str] | None:
    """依据响应类型和文件头校验允许落盘的图片格式。"""
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type == "image/svg+xml" or b"<svg" in data[:4096].lower():
        return "svg", "image/svg+xml"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg", "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif", "image/gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    return ALLOWED_IMAGE_TYPES.get(media_type)


def _save_image(symbol: str, data: bytes, content_type: str) -> dict | None:
    """把图片原子写入按市场和交易所分类的本地目录。"""
    parts = _symbol_parts(symbol)
    image_type = _image_type(content_type, data)
    if not parts or not image_type or not data or len(data) > MAX_LOGO_BYTES:
        return None
    market, exchange, code = parts
    extension, mime_type = image_type
    directory = LOGO_DIRECTORY / market / exchange
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{code}.{extension}"
    temp_path = directory / f".{code}.{threading.get_ident()}.tmp"
    temp_path.write_bytes(data)
    temp_path.replace(target)
    return {
        "path": target.relative_to(LOGO_DIRECTORY).as_posix(),
        "mime_type": mime_type,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


async def _download_image(client: httpx.AsyncClient, symbol: str, logo_url: str, semaphore: asyncio.Semaphore) -> dict | None:
    """从固定 TradingView 图标域名限量下载图片并缓存到本地。"""
    parsed = urlparse(logo_url)
    if parsed.scheme != "https" or parsed.netloc != "s3-symbol-logo.tradingview.com":
        return None
    async with semaphore:
        try:
            async with client.stream("GET", logo_url) as response:
                response.raise_for_status()
                content_length = response.headers.get("content-length")
                if content_length and int(content_length) > MAX_LOGO_BYTES:
                    return None
                chunks = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > MAX_LOGO_BYTES:
                        return None
                    chunks.append(chunk)
                data = b"".join(chunks)
                record = _save_image(symbol, data, response.headers.get("content-type", ""))
                if record:
                    record["source_url"] = logo_url
                return record
        except (httpx.HTTPError, ValueError, OSError):
            return None


async def _profile_logo(client: httpx.AsyncClient, symbol: str, semaphore: asyncio.Semaphore) -> tuple[str, str | None]:
    """并发访问 TradingView 股票资料页，只解析图标地址。"""
    parts = _symbol_parts(symbol)
    if not parts:
        return symbol, None
    _, exchange, code = parts
    source_code = str(int(code)) if exchange == "HKEX" else code
    url = f"https://cn.tradingview.com/symbols/{exchange}-{source_code}/"
    try:
        async with semaphore:
            response = await client.get(url)
        response.raise_for_status()
        return symbol, parse_symbol_logo(response.text)
    except (httpx.HTTPError, ValueError):
        return symbol, None


def _ranked_symbols(market: str) -> tuple[dict[str, list[str]], list[str]]:
    """从本地行情挑选首页可见的成交活跃和波动榜单标的。"""
    from app.modules.quotes.market_repository import get_quotes

    quotes = get_quotes(market)
    if market == "CN":
        quotes = [item for item in quotes if item.get("market") in {"SSE", "SZSE"}]
    ranked = {
        "gainers": sorted((item for item in quotes if item.get("change_percent", 0) > 0), key=lambda item: item.get("change_percent", 0), reverse=True)[:20],
        "losers": sorted((item for item in quotes if item.get("change_percent", 0) < 0), key=lambda item: item.get("change_percent", 0))[:20],
        "active": sorted(quotes, key=lambda item: item.get("turnover", 0) or 0, reverse=True)[:20],
    }
    volatile_rows = []
    for item in quotes:
        low, high = item.get("low"), item.get("high")
        try:
            volatility = (float(high) - float(low)) / float(low) * 100 if low and high and 0 < float(low) <= float(high) else None
        except (TypeError, ValueError):
            volatility = None
        if volatility is not None:
            volatile_rows.append((volatility, item))
    ranked["volatile"] = [item for _, item in sorted(volatile_rows, key=lambda pair: pair[0], reverse=True)[:20]]
    symbols = list(dict.fromkeys(item["symbol"] for rows in ranked.values() for item in rows))
    return {key: [item["symbol"] for item in rows] for key, rows in ranked.items()}, symbols


def _classification_map() -> dict[str, dict[str, str]]:
    """读取当前 TradingView 板块行业归属，仅作为图标索引分类元数据。"""
    from sqlalchemy import text
    from app.platform.database import get_engine

    with get_engine().connect() as connection:
        rows = connection.execute(text("""
            SELECT instrument.symbol, sector.name AS sector_name, industry.name AS industry_name
            FROM rel_instrument_industry membership
            JOIN dim_instrument instrument ON instrument.instrument_id=membership.instrument_id
            JOIN dim_industry industry ON industry.industry_id=membership.industry_id
              AND industry.scheme_code=membership.scheme_code AND industry.node_type='industry' AND industry.is_active
            JOIN dim_industry sector ON sector.industry_id=industry.parent_id
              AND sector.scheme_code=industry.scheme_code AND sector.node_type='sector' AND sector.is_active
            WHERE membership.scheme_code='tradingview_cn' AND membership.valid_to IS NULL
              AND instrument.market='CN' AND instrument.instrument_type='stock' AND instrument.is_active
        """)).mappings().all()
    return {row["symbol"]: {"sector": row["sector_name"], "industry": row["industry_name"]} for row in rows}


def _asset_categories(market: str, assets: dict[str, dict], rankings: dict[str, list[str]]) -> dict:
    """按交易所、板块和行业建立可检索的本地图标分类索引。"""
    exchanges: dict[str, list[str]] = {}
    sectors: dict[str, dict[str, list[str]]] = {}
    for symbol, record in assets.items():
        parts = _symbol_parts(symbol)
        if not parts or _record_path(symbol, record) is None:
            continue
        exchange = parts[1]
        exchanges.setdefault(exchange, []).append(symbol)
        sector = record.get("sector") or "未分类"
        industry = record.get("industry") or "未分类"
        sectors.setdefault(sector, {}).setdefault(industry, []).append(symbol)
    return {"exchanges": exchanges, "sectors": sectors, "rankings": rankings}


async def sync_market_mover_logos() -> dict[str, int]:
    """预热 TradingView 涨跌榜、活跃榜和社区趋势股票图标。"""
    started = datetime.now(timezone.utc)
    current = _read_manifest()
    logos_by_market = {market: dict(current["logos"].get(market, {})) for market in MOVERS_PAGES}
    assets_by_market = {market: dict(current["assets"].get(market, {})) for market in MOVERS_PAGES}
    counts = {market: 0 for market in MOVERS_PAGES}
    rankings_by_market: dict[str, dict[str, list[str]]] = {}
    errors = []
    classification = {}
    try:
        classification = _classification_map()
    except Exception as error:
        errors.append(f"分类读取：{type(error).__name__}")
    headers = {"Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
    async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers=headers) as client:
        for market, urls in MOVERS_PAGES.items():
            found = {}
            for url in urls:
                try:
                    response = await client.get(url)
                    response.raise_for_status()
                    found.update(parse_mover_logos(response.text, market))
                except (httpx.HTTPError, ValueError) as error:
                    errors.append(f"{market} 榜单：{type(error).__name__}")
            logos_by_market[market].update(found)

            try:
                ranking_symbols, current_symbols = _ranked_symbols(market)
                rankings_by_market[market] = ranking_symbols
            except Exception as error:
                current_symbols = []
                rankings_by_market[market] = {}
                errors.append(f"{market} 行情：{type(error).__name__}")

            try:
                from app.modules.market_analysis.community import get_community_trends

                for item in get_community_trends(market):
                    symbol = item.get("symbol")
                    logo_url = item.get("logo_url")
                    if symbol:
                        current_symbols.append(symbol)
                    if symbol and isinstance(logo_url, str) and urlparse(logo_url).netloc == "s3-symbol-logo.tradingview.com":
                        logos_by_market[market].setdefault(symbol, logo_url)
            except Exception:
                pass

            missing = [symbol for symbol in dict.fromkeys(current_symbols) if symbol not in logos_by_market[market]]
            profile_limit = asyncio.Semaphore(4)
            profile_logos = await asyncio.gather(*(_profile_logo(client, symbol, profile_limit) for symbol in missing))
            logos_by_market[market].update({symbol: logo for symbol, logo in profile_logos if logo})

            download_limit = asyncio.Semaphore(8)
            download_entries = []
            for symbol, logo_url in logos_by_market[market].items():
                if not isinstance(logo_url, str):
                    continue
                old_record = assets_by_market[market].get(symbol, {})
                if _record_path(symbol, old_record) is not None and old_record.get("source_url") == logo_url:
                    continue
                download_entries.append((symbol, logo_url))
            downloaded = await asyncio.gather(*(
                _download_image(client, symbol, logo_url, download_limit)
                for symbol, logo_url in download_entries
            ))
            for (symbol, _logo_url), record in zip(download_entries, downloaded):
                if not record:
                    continue
                record.update(classification.get(symbol, {}))
                assets_by_market[market][symbol] = record
                counts[market] += 1

            for symbol, record in list(assets_by_market[market].items()):
                if _record_path(symbol, record) is None:
                    assets_by_market[market].pop(symbol, None)
                    continue
                record.update(classification.get(symbol, {}))
            categories = {market: _asset_categories(market, assets_by_market[market], rankings_by_market[market])}
            _write_manifest({
                "logos": {market: logos_by_market[market]},
                "assets": {market: assets_by_market[market]},
                "categories": categories,
            })

    status = "success" if any(counts.values()) or any(assets_by_market.values()) else "failed"
    message = f"本地新增或更新 {sum(counts.values())} 个图标"
    if errors:
        message += f"；遇到 {len(errors)} 项可恢复问题"
    _write_sync_log("mover_logos", status, started, sum(counts.values()), message)
    return counts


async def prewarm_stock_logo(symbol: str) -> bool:
    """后台按需补齐单只证券图标，页面请求本身不等待远端访问。"""
    parts = _symbol_parts(symbol)
    if not parts:
        return False
    market, _, _ = parts
    manifest = _read_manifest()
    existing = manifest.get("assets", {}).get(market, {}).get(symbol)
    if _record_path(symbol, existing) is not None:
        return True
    logo_url = manifest.get("logos", {}).get(market, {}).get(symbol)
    headers = {"Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
    async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers=headers) as client:
        if not isinstance(logo_url, str):
            _, logo_url = await _profile_logo(client, symbol, asyncio.Semaphore(1))
        if not logo_url:
            return False
        record = await _download_image(client, symbol, logo_url, asyncio.Semaphore(1))
    if not record:
        return False
    if market == "CN":
        try:
            record.update(_classification_map().get(symbol, {}))
        except Exception:
            pass
    _write_manifest({"logos": {market: {symbol: logo_url}}, "assets": {market: {symbol: record}}})
    return True


def prewarm_stock_logo_background(symbol: str) -> None:
    """用 FastAPI 后台任务入口去重并运行单股图标预热。"""
    with _PREWARM_LOCK:
        if symbol in _PREWARMING:
            return
        _PREWARMING.add(symbol)
    try:
        asyncio.run(prewarm_stock_logo(symbol))
    except Exception:
        return
    finally:
        with _PREWARM_LOCK:
            _PREWARMING.discard(symbol)

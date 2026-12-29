"""请求外部 JSON 新闻服务，并按配置的字段映射规范化为新闻页面格式。"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit

import httpx

LOGGER = logging.getLogger("news_backend")
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
SOURCE_TIMEOUT_SECONDS = 10.0
DEFAULT_FIELD_MAP = {
    "title": "title",
    "published_at": "published_at",
    "publisher": "publisher",
    "url": "url",
    "summary": "summary",
    "symbols": "symbols",
    "headline_only": "headline_only",
    "country": "country",
    "market": "market",
}


def _field_map() -> dict[str, str]:
    """读取来源字段映射；配置有误时安全地回退到标准字段名。"""
    raw_value = os.getenv("NEWS_SOURCE_FIELD_MAP", "")
    if not raw_value:
        return DEFAULT_FIELD_MAP.copy()
    try:
        supplied = json.loads(raw_value)
    except json.JSONDecodeError:
        LOGGER.warning("新闻字段映射配置无效，使用默认字段名。")
        return DEFAULT_FIELD_MAP.copy()
    if not isinstance(supplied, dict):
        return DEFAULT_FIELD_MAP.copy()
    return {**DEFAULT_FIELD_MAP, **{key: value for key, value in supplied.items() if isinstance(value, str)}}


def _get_path(value: Any, path: str) -> Any:
    """按点分隔路径读取嵌套字段。"""
    current = value
    for key in filter(None, path.split(".")):
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _text(value: Any, maximum_length: int) -> str:
    """仅接受非空文本，并限制其长度。"""
    return value.strip()[:maximum_length] if isinstance(value, str) and value.strip() else ""


def _iso_datetime(value: Any) -> str | None:
    """将来源时间统一为 UTC ISO 8601 字符串。"""
    try:
        if isinstance(value, (int, float)):
            seconds = value / 1000 if value > 100_000_000_000 else value
            parsed = datetime.fromtimestamp(seconds, tz=timezone.utc)
        elif isinstance(value, str):
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            parsed = parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
            parsed = parsed.astimezone(timezone.utc)
        else:
            return None
        return parsed.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    except (ValueError, OverflowError, OSError):
        return None


def _safe_url(value: Any) -> str | None:
    """只保留不含账号密码的 HTTP 或 HTTPS 地址。"""
    candidate = _text(value, 2048)
    try:
        parsed = urlsplit(candidate)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return None
        return candidate
    except ValueError:
        return None


def _normalize_symbols(value: Any) -> list[dict[str, str]]:
    """将来源的股票字段整理为新闻页面使用的代码与名称。"""
    entries = value.split(",") if isinstance(value, str) else value if isinstance(value, list) else []
    normalized = []
    pattern = re.compile(r"^(?:(SSE|SZSE|BSE):\d{6}|HKEX:\d{5})$")
    for entry in entries[:20]:
        if isinstance(entry, str):
            raw_code, raw_name = entry, ""
        elif isinstance(entry, dict):
            raw_code = entry.get("code") or entry.get("symbol") or entry.get("ticker") or ""
            raw_name = entry.get("name") or entry.get("company") or ""
        else:
            continue
        code = _text(raw_code, 32).upper()
        if pattern.fullmatch(code):
            normalized.append({"code": code, "name": _text(raw_name, 100) or code.split(":", 1)[1]})
    return normalized


def _normalize_items(rows: list[Any], source_url: str, fields: dict[str, str]) -> list[dict[str, Any]]:
    """校验并转换新闻数组，同时按内容生成稳定的条目 ID。"""
    provider = _text(os.getenv("NEWS_SOURCE_LABEL"), 80) or (urlsplit(source_url).hostname or "新闻源")
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in rows[:500]:
        if not isinstance(row, dict):
            continue
        title = _text(_get_path(row, fields["title"]), 1000)
        published_at = _iso_datetime(_get_path(row, fields["published_at"]))
        if not title or not published_at:
            continue
        publisher = _text(_get_path(row, fields["publisher"]), 100) or provider
        url = _safe_url(_get_path(row, fields["url"]))
        identifier_source = "\n".join((publisher, published_at, title, url or ""))
        identifier = "snapshot-" + hashlib.sha256(identifier_source.encode("utf-8")).hexdigest()[:16]
        if identifier in seen:
            continue
        seen.add(identifier)
        candidate_headline_only = _get_path(row, fields["headline_only"])
        item: dict[str, Any] = {
            "id": identifier,
            "title": title,
            "published_at": published_at,
            "publisher": publisher,
            "url": url,
            "headline_only": candidate_headline_only if isinstance(candidate_headline_only, bool) else False,
            "symbols": _normalize_symbols(_get_path(row, fields["symbols"])),
        }
        summary = _text(_get_path(row, fields["summary"]), 5000)
        country = _text(_get_path(row, fields["country"]), 12).lower()
        market = _text(_get_path(row, fields["market"]), 16).lower()
        if summary:
            item["summary"] = summary
        if country:
            item["country"] = country
        if market:
            item["market"] = market
        items.append(item)
    return sorted(items, key=lambda item: item["published_at"], reverse=True)


def _locate_items(body: Any) -> list[Any] | None:
    """从常见 JSON 响应结构中找到新闻数组。"""
    configured_path = os.getenv("NEWS_SOURCE_ITEMS_PATH", "").strip()
    candidates = [_get_path(body, configured_path)] if configured_path else [
        body,
        _get_path(body, "items"),
        _get_path(body, "data.items"),
        _get_path(body, "data.list"),
        _get_path(body, "results"),
        _get_path(body, "data"),
    ]
    return next((candidate for candidate in candidates if isinstance(candidate, list)), None)


def _source_headers() -> dict[str, str]:
    """按配置构造请求头；密钥仅在后端请求中使用。"""
    headers = {"accept": "application/json"}
    api_key = os.getenv("NEWS_SOURCE_API_KEY", "")
    if api_key:
        header_name = os.getenv("NEWS_SOURCE_API_KEY_HEADER", "Authorization")
        prefix = os.getenv("NEWS_SOURCE_API_KEY_PREFIX", "Bearer")
        if not re.fullmatch(r"[A-Za-z0-9-]+", header_name):
            raise ValueError("新闻源认证请求头名称无效。")
        headers[header_name] = f"{prefix} {api_key}" if prefix else api_key
    return headers


async def fetch_news(source_url: str) -> dict[str, Any]:
    """请求已配置的 JSON 新闻源，并将响应转换为统一格式。"""
    parsed_url = urlsplit(source_url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname or parsed_url.username or parsed_url.password:
        raise ValueError("新闻源地址格式无效。")
    if parsed_url.scheme != "https" and parsed_url.hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("外部新闻源必须使用 HTTPS。")

    async with httpx.AsyncClient(timeout=SOURCE_TIMEOUT_SECONDS, follow_redirects=False) as client:
        async with client.stream("GET", source_url, headers=_source_headers()) as response:
            response.raise_for_status()
            content_length = response.headers.get("content-length")
            if content_length and int(content_length) > MAX_RESPONSE_BYTES:
                raise ValueError("新闻源响应超出大小限制。")
            chunks: list[bytes] = []
            total_bytes = 0
            async for chunk in response.aiter_bytes():
                total_bytes += len(chunk)
                if total_bytes > MAX_RESPONSE_BYTES:
                    raise ValueError("新闻源响应超出大小限制。")
                chunks.append(chunk)

    body = json.loads(b"".join(chunks).decode("utf-8-sig"))
    rows = _locate_items(body)
    if rows is None:
        raise ValueError("新闻源响应中没有可识别的新闻数组。")
    items = _normalize_items(rows, source_url, _field_map())
    now = datetime.now(timezone.utc)
    return {
        "source": "news_api",
        "data_mode": "live",
        "provider": _text(os.getenv("NEWS_SOURCE_LABEL"), 80) or parsed_url.hostname,
        "fetched_at": now.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "as_of": items[0]["published_at"] if items else now.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "items": items,
        "count": len(items),
    }

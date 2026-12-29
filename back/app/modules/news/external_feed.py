"""数据库新闻不可用时的外部新闻服务回退：短缓存与过期缓存策略。"""

from __future__ import annotations

import logging
import os
import time
from typing import Any

from app.adapters.news_api.client import fetch_news

LOGGER = logging.getLogger("news_backend")
_SOURCE_CACHE: dict[str, Any] | None = None
_CACHE_EXPIRES_AT = 0.0


async def get_external_news() -> dict[str, Any]:
    """优先读取外部来源，并处理短缓存、过期缓存。"""
    global _SOURCE_CACHE, _CACHE_EXPIRES_AT
    source_url = os.getenv("NEWS_SOURCE_URL", "").strip()
    if not source_url:
        raise RuntimeError("无可用新闻源")
    now = time.monotonic()
    if _SOURCE_CACHE is not None and _CACHE_EXPIRES_AT > now:
        return _SOURCE_CACHE
    try:
        payload = await fetch_news(source_url)
        cache_seconds = max(0, int(os.getenv("NEWS_CACHE_SECONDS", "60")))
        _SOURCE_CACHE = payload
        _CACHE_EXPIRES_AT = now + cache_seconds
        return payload
    except Exception:
        LOGGER.warning("新闻源获取失败，将返回最近缓存。")
        if _SOURCE_CACHE is not None:
            return {
                **_SOURCE_CACHE,
                "data_mode": "stale_cache",
                "warning": "新闻源暂时不可用，当前显示最近一次成功获取的缓存。",
            }
        raise RuntimeError("无可用新闻源")

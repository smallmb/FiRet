"""统一新闻接口：优先返回已入库新闻，数据库不可用时回退到外部新闻服务。"""

from __future__ import annotations

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.entrypoints.api.business_routes import stored_news_payload
from app.modules.news.external_feed import get_external_news

LOGGER = logging.getLogger("news_backend")
_HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}

router = APIRouter()


@router.get("/api/v1/news")
async def news() -> JSONResponse:
    """提供统一的新闻响应；异常时不向前端暴露内部配置或请求细节。"""
    try:
        try:
            stored = await run_in_threadpool(stored_news_payload)
        except Exception:
            LOGGER.warning("新闻数据库暂不可用，继续尝试原有新闻服务。")
            stored = None
        return JSONResponse(
            content=stored if stored is not None else await get_external_news(),
            headers=_HEADERS,
        )
    except Exception:
        LOGGER.error("新闻服务读取失败。")
        return JSONResponse(status_code=500, content={"error": "新闻服务暂不可用。"}, headers=_HEADERS)

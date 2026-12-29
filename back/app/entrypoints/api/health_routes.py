"""服务健康检查：确认后端与 PostgreSQL 的实际连通状态。"""

from __future__ import annotations

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.platform.database import get_engine

LOGGER = logging.getLogger("news_backend")

router = APIRouter()


@router.get("/health")
@router.get("/api/v1/health")
def health() -> JSONResponse:
    """检查后端与 PostgreSQL 的实际连通状态。"""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as error:
        # 健康接口只记录异常类型，避免把数据库地址或认证信息写入响应和日志。
        LOGGER.warning("数据库健康检查失败：%s", type(error).__name__)
        return JSONResponse(
            status_code=503,
            content={
                "status": "error",
                "service": "market-news-backend",
                "dependencies": {"database": "unavailable"},
            },
        )
    return JSONResponse(
        content={
            "status": "ok",
            "service": "market-news-backend",
            "dependencies": {"database": "ok"},
        }
    )

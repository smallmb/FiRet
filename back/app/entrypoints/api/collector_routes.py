"""采集服务诊断及启动恢复设置。"""
import logging

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, StrictBool

from app.entrypoints.api.local_settings import guard
from app.modules.quotes.recovery import recovery_enabled, set_recovery

from app.modules.data_sources.monitoring import collector_health
from app.platform.database import get_engine

router = APIRouter(prefix="/api/v1/collectors", tags=["collectors"])
LOGGER = logging.getLogger(__name__)


@router.get("/health")
def health(hours: int = Query(24, ge=1, le=168)):
    try:
        with get_engine().connect() as conn:
            conn.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
            return collector_health(conn, hours=hours)
    except Exception:
        LOGGER.exception("Collector health query failed")
        raise HTTPException(status_code=503, detail="Collector diagnostics unavailable")


class RecoverySettings(BaseModel):
    """只接受显式布尔值，防止字符串误开关。"""
    enabled: StrictBool


@router.get("/recovery")
def get_recovery(request: Request, response: Response):
    guard(request)
    response.headers["Cache-Control"] = "no-store"
    return {"enabled": recovery_enabled()}


@router.put("/recovery")
def update_recovery(settings: RecoverySettings, request: Request, response: Response):
    guard(request, mutation=True)
    try:
        set_recovery(settings.enabled)
    except OSError as exc:
        raise HTTPException(503, "无法保存自动恢复设置") from exc
    return get_recovery(request, response)


@router.post("/delisted/sync")
def trigger_delisted_sync(request: Request, response: Response):
    """手动触发一次交易所退市名单核对并更新退市状态。"""
    guard(request, mutation=True)
    response.headers["Cache-Control"] = "no-store"
    from app.modules.instruments.delisting import sync_delisted_stocks

    try:
        return sync_delisted_stocks()
    except Exception as exc:
        LOGGER.exception("Manual delisted sync failed")
        raise HTTPException(503, f"退市名单核对失败：{type(exc).__name__}") from exc


@router.post("/news/dedupe")
def trigger_news_dedupe(request: Request, response: Response, dry_run: bool = Query(default=False)):
    """手动触发跨源历史重复新闻归并清理（支持 dry_run 预览）。"""
    guard(request, mutation=True)
    response.headers["Cache-Control"] = "no-store"
    from app.modules.news.dedupe import cleanup_historical_duplicates

    try:
        return cleanup_historical_duplicates(dry_run=dry_run)
    except Exception as exc:
        LOGGER.exception("Manual news dedupe failed")
        raise HTTPException(503, f"新闻去重任务失败：{type(exc).__name__}") from exc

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

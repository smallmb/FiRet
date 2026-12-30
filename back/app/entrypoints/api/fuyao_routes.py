"""本机扶摇数据源凭据设置与状态接口。"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app.adapters.fuyao.client import ProviderError, get
from app.adapters.fuyao.credentials import clear_key, read_key, save_key
from app.entrypoints.api.local_settings import guard
from app.platform.database import get_engine


class FuyaoKeyPayload(BaseModel):
    api_key: SecretStr = Field(min_length=1, max_length=512)


def _fuyao_guard(request: Request, response: Response):
    guard(request, mutation=request.method != "GET")
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(
    prefix="/api/v1/settings/fuyao",
    tags=["local-data-source"],
    dependencies=[Depends(_fuyao_guard)],
)


def status():
    try:
        configured = bool(read_key())
        error = None
    except Exception:
        configured = False
        error = "无法读取本地加密凭证"
    with get_engine().connect() as c:
        rows = c.execute(text("""SELECT capability,status,count(*) tasks,sum(rows_written) rows_written,max(last_success_at) last_success_at
          FROM collector_fuyao_task GROUP BY capability,status ORDER BY capability,status""")).mappings().all()
    return {"configured": configured, "error": error, "tasks": [dict(r) for r in rows]}


@router.get("")
def get_settings():
    return status()


@router.put("")
async def put_settings(payload: FuyaoKeyPayload):
    key = payload.api_key.get_secret_value().strip()
    if not key:
        raise HTTPException(400, "凭证格式无效")
    try:
        await run_in_threadpool(get, key, "test", {"q": "600519", "limit": 1})
    except (ValueError, ProviderError) as exc:
        raise HTTPException(
            400,
            "凭证或连接验证失败：" + (str(exc.code) if isinstance(exc, ProviderError) else "格式无效"),
        ) from None
    try:
        save_key(key)
    except Exception:
        raise HTTPException(500, "本地凭证加密保存失败") from None
    # A replacement credential can authorize previously deferred capabilities.
    with get_engine().begin() as c:
        c.execute(text(
            "UPDATE collector_fuyao_task SET next_run_at=now(),status='pending',attempts=0,last_error=NULL "
            "WHERE status IN ('deferred','retry')"
        ))
    return {"configured": True, "validated": True}


@router.delete("")
def delete_settings():
    clear_key()
    return {"configured": False}

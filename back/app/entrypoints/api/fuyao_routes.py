from fastapi import APIRouter,HTTPException,Request,Response
from sqlalchemy import text
from app.entrypoints.api.local_settings import guard
from app.platform.database import get_engine
from app.adapters.fuyao.credentials import read_key,save_key,clear_key
from app.adapters.fuyao.client import get,ProviderError

router=APIRouter(prefix="/api/v1/settings/fuyao",tags=["local-data-source"])

def status():
    try:configured=bool(read_key());error=None
    except Exception:configured=False;error="无法读取本地加密凭证"
    with get_engine().connect() as c:
        rows=c.execute(text("""SELECT capability,status,count(*) tasks,sum(rows_written) rows_written,max(last_success_at) last_success_at
          FROM collector_fuyao_task GROUP BY capability,status ORDER BY capability,status""")).mappings().all()
    return {"configured":configured,"error":error,"tasks":[dict(r) for r in rows]}

@router.get("")
def get_settings(request:Request,response:Response):
    guard(request);response.headers["Cache-Control"]="no-store"
    return status()

@router.put("")
async def put_settings(request:Request,response:Response):
    guard(request,True);response.headers["Cache-Control"]="no-store"
    try:
        if int(request.headers.get("content-length","0"))>4096:raise ValueError()
        body=await request.json()
        key=body["api_key"].strip()
        if not isinstance(key,str):raise ValueError()
    except Exception:raise HTTPException(400,"凭证格式无效") from None
    from starlette.concurrency import run_in_threadpool
    try:await run_in_threadpool(get,key,"test",{"q":"600519","limit":1})
    except (ValueError,ProviderError) as exc:raise HTTPException(400,"凭证或连接验证失败："+(str(exc.code) if isinstance(exc,ProviderError) else "格式无效")) from None
    try:save_key(key)
    except Exception:raise HTTPException(500,"本地凭证加密保存失败") from None
    # A replacement credential can authorize previously deferred capabilities.
    with get_engine().begin() as c:
        c.execute(text("UPDATE collector_fuyao_task SET next_run_at=now(),status='pending',attempts=0,last_error=NULL WHERE status IN ('deferred','retry')"))
    return {"configured":True,"validated":True}

@router.delete("")
def delete_settings(request:Request,response:Response):
    guard(request,True);response.headers["Cache-Control"]="no-store";clear_key()
    return {"configured":False}

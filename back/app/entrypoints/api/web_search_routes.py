"""本机联网搜索设置及连接测试。"""
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from app.adapters.web_search import SearchConfig, SearchError, load_config, save_config, web_search
from app.entrypoints.api.local_settings import guard

router = APIRouter(prefix="/api/v1/settings/web-search", tags=["web-search"])


@router.get("")
def current(request: Request):
    guard(request)
    return load_config()


@router.put("")
def update(body: SearchConfig, request: Request):
    guard(request, mutation=True)
    save_config(body)
    return body


@router.post("/test")
async def test(body: SearchConfig, request: Request):
    guard(request, mutation=True)
    try:
        result = await run_in_threadpool(web_search, "金融新闻", "news", body)
    except SearchError as exc:
        raise HTTPException(502, str(exc)) from None
    if not result["results"]:
        raise HTTPException(502, "搜索服务已连接，但未返回可用结果，请检查搜索引擎状态。")
    return {"count": len(result["results"]), "search_scope": result["search_scope"]}

"""独立行情查询，固定品种范围并合并并发请求。"""
import asyncio
from time import monotonic
from typing import Literal

from fastapi import APIRouter, HTTPException
from app.adapters.public_markets import read_market

router = APIRouter()
_cache = {}
_locks = {}


@router.get("/api/v1/market/public/{group}")
async def quotes(group: Literal["currencies", "futures", "yield"]):
    """缓存五分钟，失败不回填样本行情。"""
    async with _locks.setdefault(group, asyncio.Lock()):
        stamp, rows = _cache.get(group, (0, []))
        if not rows or monotonic() - stamp >= 300:
            rows = await read_market(group)
            if not rows:
                raise HTTPException(503, "暂未取得行情")
            _cache[group] = monotonic(), rows
        return {"data": rows}

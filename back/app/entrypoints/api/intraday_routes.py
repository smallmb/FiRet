"""将数据库中的当日分时变动以 SSE 增量发送给前端。"""

import asyncio
import json
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.modules.quotes.watch import SYMBOL_PATTERN, watch_intraday
from app.modules.instruments.codes import INDEX_CODE_BY_SYMBOL, RETIRED_INDICES
from app.entrypoints.api.market_routes import _intraday_payload

router = APIRouter(prefix="/api/v1/market/intraday")


def intraday_delta(payload: dict[str, Any], previous: dict | None) -> tuple[str | None, dict, dict]:
    """首次及跨日/跨时段发送快照，其后只发送新增或被修订的分钟。"""
    data = payload["data"]
    session = (data.get("session_date"), (data.get("active_session") or {}).get("name"))
    rows = {bar["time"]: bar for bar in data["bars"]}
    fingerprints = {stamp: tuple(row.get(key) for key in ("open", "high", "low", "close", "volume", "turnover", "average"))
                    for stamp, row in rows.items()}
    metadata = (session, data.get("requested_date"), data.get("display_mode"), data.get("next_open_at"), data.get("market_status"), payload.get("data_mode"), payload.get("warning"), data.get("ohlc_available"))
    state = {"session": session, "rows": fingerprints, "metadata": metadata}
    if previous is None or previous["session"] != session or set(previous["rows"]) - set(rows):
        return "snapshot", payload, state
    changed = [row for stamp, row in rows.items() if previous["rows"].get(stamp) != fingerprints[stamp]]
    if not changed and previous["metadata"] == metadata:
        return None, {}, state
    return "update", {**payload, "data": {**data, "bars": changed}}, state


@router.get("/stream")
async def intraday_stream(request: Request, kind: Literal["index", "stock"], symbol: str = Query(max_length=32)) -> StreamingResponse:
    """保持只读行情接口；独立采集器负责开市触发和数据库幂等写入。"""
    symbol = symbol.upper()
    if symbol in RETIRED_INDICES or not SYMBOL_PATTERN.fullmatch(symbol) or (kind == "stock" and not symbol.split(":")[1].isdigit()):
        raise HTTPException(status_code=422, detail="分时订阅代码无效")
    if kind == "index" and symbol not in INDEX_CODE_BY_SYMBOL and not symbol.startswith("HKEX:"):
        raise HTTPException(status_code=422, detail="分时指数代码无效")

    async def events():
        """重连发送完整当日快照；连接空闲时仍发送心跳并检测日期切换。"""
        previous = None
        yield "retry: 3000\n\n"
        while not await request.is_disconnected():
            await run_in_threadpool(watch_intraday, kind, symbol)
            payload = await run_in_threadpool(_intraday_payload, kind, symbol)
            event, message, previous = intraday_delta(payload, previous)
            if event:
                yield f"event: {event}\ndata: {json.dumps(jsonable_encoder(message), ensure_ascii=False)}\n\n"
            else:
                yield ": heartbeat\n\n"
            await asyncio.sleep(3)

    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no",
    })

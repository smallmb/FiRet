"""仅允许本机前端读写采集设置。"""
from fastapi import HTTPException, Request

ORIGINS = {f"http://{host}:{port}" for host in ("127.0.0.1", "localhost") for port in (5174, 4173, 8000)}


def guard(request: Request, mutation: bool = False):
    """校验本机来源，写入时还需设置页专用请求头。"""
    if not request.client or request.client.host not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "local only")
    origin = request.headers.get("origin")
    if origin and origin not in ORIGINS:
        raise HTTPException(403, "local origin only")
    if mutation and (origin not in ORIGINS or request.headers.get("x-firet-settings") != "1"):
        raise HTTPException(403, "local settings only")

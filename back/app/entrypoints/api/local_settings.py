"""仅允许受信任本机或显式启用的反向代理内网来源读写本地设置。"""
from __future__ import annotations

import ipaddress
import os
from urllib.parse import urlsplit

from fastapi import HTTPException, Request

ORIGINS = {f"http://{host}:{port}" for host in ("127.0.0.1", "localhost") for port in (5174, 4173, 8000)}


def allowed_origins() -> list[str]:
    """返回默认本机前端来源与 FIRET_ALLOWED_ORIGINS 额外允许来源的并集。"""
    extra = {
        item.strip().rstrip("/")
        for item in os.getenv("FIRET_ALLOWED_ORIGINS", "").split(",")
        if item.strip()
    }
    return sorted(ORIGINS | extra)


def _allow_private_network() -> bool:
    return os.getenv("FIRET_ALLOW_PRIVATE_NETWORK", "").strip().lower() in {"1", "true", "yes"}


def _is_allowed_client(host: str | None) -> bool:
    if not host:
        return False
    if host in ("127.0.0.1", "::1"):
        return True
    try:
        addr = ipaddress.ip_address(host.split("%", 1)[0])
    except ValueError:
        return False
    target = getattr(addr, "ipv4_mapped", None) or addr
    if target.is_loopback:
        return True
    if _allow_private_network() and target.is_private and not target.is_link_local:
        return True
    return False


def _normalize_netloc(scheme: str, netloc: str) -> str:
    value = netloc.strip().lower()
    if scheme == "http" and value.endswith(":80"):
        return value[:-3]
    if scheme == "https" and value.endswith(":443"):
        return value[:-4]
    return value


def is_trusted_origin(request: Request) -> bool:
    """校验 Origin 是否在白名单中，或在反向代理内网模式下与 Host 同源。"""
    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    if not origin:
        return False
    if origin in set(allowed_origins()):
        return True
    if not _allow_private_network():
        return False
    host = (request.headers.get("host") or "").strip()
    if not host:
        return False
    parsed = urlsplit(origin)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.netloc
        or parsed.path
        or parsed.query
        or parsed.fragment
        or parsed.username is not None
        or parsed.password is not None
    ):
        return False
    return _normalize_netloc(parsed.scheme, parsed.netloc) == _normalize_netloc(parsed.scheme, host)


def guard(request: Request, mutation: bool = False):
    """校验客户端来源与 Origin，写入时还需设置页专用请求头。"""
    client_host = request.client.host if request.client else None
    if not _is_allowed_client(client_host):
        raise HTTPException(403, "local only")
    origin = request.headers.get("origin")
    if origin and not is_trusted_origin(request):
        raise HTTPException(403, "local origin only")
    if mutation and (not is_trusted_origin(request) or request.headers.get("x-firet-settings") != "1"):
        raise HTTPException(403, "local settings only")

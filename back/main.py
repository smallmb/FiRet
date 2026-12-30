"""市场与新闻数据服务的 HTTP 入口：加载配置并组装各业务路由。"""

from __future__ import annotations

from collections.abc import Sequence
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import SecretStr
import uvicorn

# 从后端目录加载开发环境配置，避免依赖启动命令的当前目录；先于路由导入，供导入期读取配置。
BACK_DIRECTORY = Path(__file__).resolve().parent
load_dotenv(BACK_DIRECTORY / ".env")

from app.entrypoints.api.business_routes import router as business_data_router
from app.entrypoints.api.chart_copilot_routes import router as chart_copilot_router
from app.entrypoints.api.collector_routes import router as collector_router
from app.entrypoints.api.fuyao_routes import router as fuyao_router
from app.entrypoints.api.health_routes import router as health_router
from app.entrypoints.api.intraday_routes import router as intraday_router
from app.entrypoints.api.local_settings import allowed_origins
from app.entrypoints.api.market_analysis_routes import router as market_analysis_router
from app.entrypoints.api.market_routes import router as market_data_router
from app.entrypoints.api.model_settings_routes import router as model_settings_router
from app.entrypoints.api.web_search_routes import router as web_search_router
from app.entrypoints.api.news_routes import router as news_router
from app.entrypoints.api.public_markets import router as public_markets_router  # noqa: E402

from app.entrypoints.workers.news_review import lifespan

_SENSITIVE_FIELD_TOKENS = ("api_key", "apikey", "secret", "password", "token")


def _is_sensitive_key(key: Any) -> bool:
    if not isinstance(key, str):
        return False
    lowered = key.lower()
    return any(token in lowered for token in _SENSITIVE_FIELD_TOKENS)


def _redact_sensitive(value: Any) -> Any:
    if isinstance(value, SecretStr):
        return "[REDACTED]"
    if isinstance(value, (bytes, bytearray)):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {
            key: ("[REDACTED]" if _is_sensitive_key(key) else _redact_sensitive(item))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_redact_sensitive(item) for item in value]
    return value


def sanitize_validation_errors(errors: Sequence[Any]) -> list[dict[str, Any]]:
    """清理请求校验错误中的敏感字段输入值，防止密钥在 422 响应中回显。"""
    cleaned: list[dict[str, Any]] = []
    for raw in errors:
        item = dict(raw)
        loc = item.get("loc") or ()
        sensitive_loc = any(_is_sensitive_key(part) for part in loc)
        if "input" in item:
            if item.get("type") == "json_invalid":
                item.pop("input", None)
            elif sensitive_loc:
                item["input"] = "[REDACTED]"
            else:
                item["input"] = _redact_sensitive(item["input"])
        if "ctx" in item and isinstance(item["ctx"], dict):
            if sensitive_loc:
                item.pop("ctx", None)
            else:
                item["ctx"] = {
                    key: (
                        "[REDACTED]"
                        if _is_sensitive_key(key)
                        else str(val)
                        if isinstance(val, BaseException)
                        else _redact_sensitive(val)
                    )
                    for key, val in item["ctx"].items()
                }
        cleaned.append(item)
    return cleaned


app = FastAPI(lifespan=lifespan, title="市场与新闻数据服务", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["x-vercel-ai-ui-message-stream"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """统一脱敏 422 参数校验响应，避免 api_key/secret/password/token 被原样返回。"""
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(sanitize_validation_errors(exc.errors()))},
    )


# 保持原有注册顺序，避免同前缀路由的匹配优先级发生变化。
for _router in (
    public_markets_router,
    market_data_router,
    business_data_router,
    intraday_router,
    collector_router,
    market_analysis_router,
    chart_copilot_router,
    fuyao_router,
    model_settings_router,
    web_search_router,
    health_router,
    news_router,
):
    app.include_router(_router)


if __name__ == "__main__":
    # 通过统一入口启动服务，并读取环境变量中的监听端口。
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("NEWS_PORT", "8000")))

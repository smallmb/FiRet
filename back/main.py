"""市场与新闻数据服务的 HTTP 入口：加载配置并组装各业务路由。"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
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
from app.entrypoints.api.market_analysis_routes import router as market_analysis_router
from app.entrypoints.api.market_routes import router as market_data_router
from app.entrypoints.api.model_settings_routes import router as model_settings_router
from app.entrypoints.api.web_search_routes import router as web_search_router
from app.entrypoints.api.news_routes import router as news_router
from app.entrypoints.api.public_markets import router as public_markets_router  # noqa: E402

from app.entrypoints.workers.news_review import lifespan

app = FastAPI(lifespan=lifespan, title="市场与新闻数据服务", docs_url=None, redoc_url=None)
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

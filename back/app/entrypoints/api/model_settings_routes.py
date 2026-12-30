"""本机模型配置。列表和测试只使用当前草稿，提交保存后才切换运行配置。"""
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr, StrictStr, ValidationError
from starlette.concurrency import run_in_threadpool

from app.adapters.news_model_config import ModelConfig, ModelUnavailable, load_config, resolve_config, save_config
from app.modules.news import review_schedule as schedule
from app.modules.instruments.instrument_model import InstrumentDimension
from app.platform.database import get_session_factory
from sqlalchemy import select
from app.adapters.news_models import NewsAPI, list_models
from app.entrypoints.api.local_settings import guard


class ModelSettingsDraft(BaseModel):
    base_url: StrictStr = Field(default="", max_length=2048)
    api_key: SecretStr = Field(default=SecretStr(""), max_length=4096)
    model: StrictStr = Field(default="", max_length=512)
    embedding_model: StrictStr = Field(default="", max_length=512)


def _local_only(request: Request, response: Response):
    """先验证本机来源，防止其他网页利用已保存的 API Key 发起请求。"""
    guard(request, mutation=request.method != "GET")
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(prefix="/api/v1/settings/models", tags=["local-models"], dependencies=[Depends(_local_only)])


async def _draft(request: Request, *, require_model=True):
    """使用 Pydantic 与 SecretStr 校验请求草稿，避免在错误中回显密钥。"""
    try:
        raw = await request.body()
        if len(raw) > 16384:
            raise ValueError
        draft = ModelSettingsDraft.model_validate_json(raw)
        return resolve_config({
            "base_url": draft.base_url,
            "api_key": draft.api_key.get_secret_value(),
            "model": draft.model,
            "embedding_model": draft.embedding_model,
        }, require_model=require_model)
    except ModelUnavailable as exc:
        raise HTTPException(400, str(exc)) from None
    except (ValueError, ValidationError):
        raise HTTPException(400, "模型配置格式无效。") from None


@router.get("")
def current():
    """只返回公开配置和密钥是否已设置。"""
    try:
        return load_config().public()
    except ModelUnavailable as exc:
        raise HTTPException(500, str(exc)) from None


@router.post("/list")
async def discover(request: Request):
    config = await _draft(request, require_model=False)
    try:
        return {"models": await run_in_threadpool(list_models, config)}
    except ModelUnavailable as exc:
        raise HTTPException(502, str(exc)) from None


@router.post("/test")
async def test_connection(request: Request):
    config = await _draft(request)
    start = monotonic()
    try:
        await run_in_threadpool(NewsAPI(config).test_connection)
    except ModelUnavailable as exc:
        raise HTTPException(502, str(exc)) from None
    return {"elapsed_ms": round((monotonic() - start) * 1000)}


def _persist(config: ModelConfig):
    try:
        save_config(config)
        return config.public()
    except ModelUnavailable as exc:
        raise HTTPException(500, str(exc)) from None


@router.put("")
async def update(request: Request):
    return _persist(await _draft(request))


@router.delete("")
def disable():
    """清除本机密钥，并明确停用可能仍存在的环境配置。"""
    return _persist(ModelConfig())


@router.get("/schedule")
def current_schedule():
    """仅提供本机计划和北京时间当天请求数。"""
    return dict(plan=schedule.plan(), usage=schedule.usage())


@router.put("/schedule")
def set_schedule(body: schedule.Schedule):
    """启用前验证全部证券及已保存的模型配置，不发推理请求。"""
    if body.enabled:
        if not body.symbols or not load_config().configured:
            raise HTTPException(400, "请先保存模型配置并填写证券代码。")
        with get_session_factory()() as session:
            query = select(InstrumentDimension.symbol).where(
                InstrumentDimension.instrument_type == "stock", InstrumentDimension.symbol.in_(body.symbols))
            if set(session.scalars(query)) != set(body.symbols):
                raise HTTPException(400, "有未识别的股票代码，请检查市场前缀。")
    schedule.persist(schedule.PLAN, body)
    return current_schedule()

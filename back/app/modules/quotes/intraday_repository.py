"""对四类资产的一分钟行情事实表执行幂等写入与读取。"""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select, or_
from sqlalchemy.dialects.postgresql import insert

from app.platform.database import get_session_factory
from app.modules.quotes.models import AStockIntradayBar, HKIndexIntradayBar, HKStockIntradayBar, MainlandIndexIntradayBar
from app.modules.instruments.repository import upsert_instruments
from app.modules.quotes.market_repository import (
    _index_market_from_symbol,
    _index_models,
    _index_seed,
    _stock_market_from_symbol,
    _stock_models,
    _stock_seed,
)

SHANGHAI = ZoneInfo("Asia/Shanghai")


def shanghai_now() -> datetime:
    """分钟行情统一使用北京时间判断当日，避免依赖服务器本地时区。"""
    return datetime.now(SHANGHAI)


def _intraday_model(kind: str, symbol: str) -> type:
    """按行情类型及市场代码选择分钟事实表。"""
    is_hk = symbol.startswith("HKEX:")
    if kind == "index":
        return HKIndexIntradayBar if is_hk else MainlandIndexIntradayBar
    return HKStockIntradayBar if is_hk else AStockIntradayBar


def save_intraday_bars(kind: str, symbol: str, bars: list[dict[str, Any]], provider: str, source_api: str,
                       *, missing_only: bool = False) -> int:
    """按资产所属市场拆分写入分钟行情，重复采集不会重复插入。"""
    if not bars:
        return 0
    now = datetime.now(timezone.utc)
    rows = []
    for bar in bars:
        # 内地股票的高低价为必填，不能用单一价格伪造。
        if kind == "stock" and not symbol.startswith("HKEX:") and (
            bar.get("high") is None or bar.get("low") is None
        ):
            continue
        moment = datetime.fromisoformat(bar["time"])
        rows.append({
            "symbol": symbol,
            "trade_date": moment.astimezone(SHANGHAI).date(),
            "bar_time": moment,
            **{key: Decimal(str(bar[key])) if bar.get(key) is not None else None for key in (
                "open", "high", "low", "close", "volume", "turnover", "average",
            )},
            "currency": "POINT" if kind == "index" else "HKD" if symbol.startswith("HKEX:") else "CNY",
            "volume_unit": "unknown" if kind == "index" and source_api in {"tencent_minute_query", "tencent_day_query"} else "share",
            "provider": provider,
            "source_api": source_api,
            "fetched_at": now,
        })
    if not rows:
        return 0
    inserted = 0
    model = _intraday_model(kind, symbol)
    if kind == "index":
        dimension_model = _index_models(_index_market_from_symbol(symbol))[0]
        seed = _index_seed(symbol, provider, now)
    else:
        dimension_model = _stock_models(_stock_market_from_symbol(symbol))[0]
        seed = _stock_seed(symbol, provider, now)
    with get_session_factory()() as session, session.begin():
        if seed:
            session.execute(insert(dimension_model).values(seed).on_conflict_do_nothing(
                index_elements=[dimension_model.symbol],
            ))
            dimension = session.get(dimension_model, symbol)
            if dimension:
                upsert_instruments(session, [{
                    "symbol": dimension.symbol, "market": dimension.market, "name": dimension.name,
                    "currency": dimension.currency, "is_active": getattr(dimension, "is_active", True),
                    "source": dimension.source, "fetched_at": dimension.fetched_at,
                }], kind, provider, now)
        for offset in range(0, len(rows), 500):
            statement = insert(model).values(rows[offset:offset + 500])
            if missing_only:
                # 与实时采集并行时，只插入仍然缺失的分钟，不改写已有来源。
                result = session.execute(statement.on_conflict_do_nothing(
                    index_elements=[model.symbol, model.bar_time],
                ).returning(model.bar_time))
                inserted += len(result.scalars().all())
                continue
            session.execute(statement.on_conflict_do_update(
                index_elements=[model.symbol, model.bar_time],
                set_={key: getattr(statement.excluded, key) for key in rows[0] if key not in {"symbol", "bar_time"}},
                # 仅含价格的记录不能覆盖完整的分钟行情。
                where=or_(statement.excluded.high.is_not(None),model.high.is_(None)),
            ))
    return inserted if missing_only else len(rows)


def get_intraday_bars(kind: str, symbol: str, trade_day: date | None = None) -> list[dict[str, Any]]:
    """默认只返回北京时间当天的记录；没有当日记录时返回空数组。"""
    model = _intraday_model(kind, symbol)
    selected_day = trade_day or shanghai_now().date()
    with get_session_factory()() as session:
        query = select(model).where(model.symbol == symbol, model.trade_date == selected_day).order_by(model.bar_time)
        return [{
            "time": row.bar_time.astimezone(SHANGHAI).isoformat(timespec="seconds"),
            **{key: float(getattr(row, key)) if getattr(row, key) is not None else None for key in (
                "open", "high", "low", "close", "volume", "turnover", "average",
            )},
            "currency": row.currency,
            "volume_unit": row.volume_unit,
            "as_of": row.bar_time.astimezone(SHANGHAI).isoformat(timespec="seconds"),
            "provider": row.provider,
            "source_api": row.source_api,
            "fetched_at": row.fetched_at,
        } for row in session.scalars(query)]


def previous_close(kind: str, symbol: str, trade_date: date) -> float | None:
    """用目标交易日前的不复权收盘价作为涨跌基准。"""
    if kind == "index":
        daily_model = _index_models(_index_market_from_symbol(symbol))[2]
        statement = select(daily_model.close).where(daily_model.symbol == symbol, daily_model.trade_date < trade_date)
    else:
        daily_model = _stock_models(_stock_market_from_symbol(symbol))[2]
        statement = select(daily_model.close).where(
            daily_model.symbol == symbol,
            daily_model.trade_date < trade_date,
            daily_model.adjust_mode == "none",
        )
    statement = statement.order_by(daily_model.trade_date.desc()).limit(1)
    with get_session_factory()() as session:
        value = session.scalar(statement)
    return float(value) if value is not None else None

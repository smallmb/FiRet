"""为研究查询读取达到发布延迟的指数行情及其昨收。"""

from datetime import datetime, timedelta

from sqlalchemy import select

from app.modules.instruments.codes import RETIRED_INDICES
from app.modules.instruments.exchange_models import HKIndexDimension, MainlandIndexDimension
from app.modules.quotes.models import (
    HKIndexDailyBar, HKIndexIntradayBar, MainlandIndexDailyBar, MainlandIndexIntradayBar,
)
from app.modules.quotes.trading_calendar import (
    SHANGHAI, completed_daily_date, observed_quote_age, previous_session_date, session_close_at, session_context,
)
from app.platform.database import get_session_factory

PUBLICATION_DELAY = timedelta(minutes=15)


def _published_index(session, dimension, minute_model, daily_model, now):
    """先限定可发布时点，再选择最新分钟或完整日线，并按前一交易日计算涨跌。"""
    symbol = dimension.symbol
    cutoff = now - PUBLICATION_DELAY
    minute = session.scalar(select(minute_model).where(
        minute_model.symbol == symbol, minute_model.bar_time <= cutoff, minute_model.fetched_at <= now,
    ).order_by(minute_model.bar_time.desc()).limit(1))
    daily_rows = session.scalars(select(daily_model).where(
        daily_model.symbol == symbol,
        daily_model.trade_date <= completed_daily_date(symbol, now),
        daily_model.fetched_at <= now,
    ).order_by(daily_model.trade_date.desc()).limit(5)).all()
    # 盘中采集的日线不能冒充完整收盘记录。
    daily = next((row for row in daily_rows if row.fetched_at >= session_close_at(symbol, row.trade_date.isoformat())), None)
    daily_time = session_close_at(symbol, daily.trade_date.isoformat()) if daily else None
    if daily and (not minute or daily_time >= minute.bar_time):
        chosen, stamp, kind = daily, daily_time, "close"
        trade_day = daily.trade_date
    elif minute:
        chosen, stamp, kind = minute, minute.bar_time, "intraday"
        trade_day = minute.trade_date
    else:
        return None

    previous_day = previous_session_date(symbol, trade_day.isoformat())
    previous = session.scalar(select(daily_model).where(
        daily_model.symbol == symbol, daily_model.trade_date == previous_day, daily_model.fetched_at <= now,
    ))
    if previous and previous.fetched_at < session_close_at(symbol, previous_day.isoformat()):
        previous = None
    if previous is None:
        # 部分香港指数只有分钟记录，必须取前一交易日收盘时刻的记录。
        previous = session.scalar(select(minute_model).where(
            minute_model.symbol == symbol, minute_model.trade_date == previous_day,
            minute_model.bar_time == session_close_at(symbol, previous_day.isoformat()),
            minute_model.fetched_at <= now,
        ))
    price = float(chosen.close)
    previous_close = float(previous.close) if previous and previous.close > 0 else None
    expected_day = session_context(symbol, cutoff)["session_date"]
    age = observed_quote_age(symbol, stamp, cutoff) if kind == "intraday" else None
    stale = trade_day.isoformat() < expected_day or (age is not None and age > 300)
    return {
        "symbol": symbol, "name": dimension.display_name or dimension.name,
        "price": price, "change_percent": (price / previous_close - 1) * 100 if previous_close else None,
        "previous_close": previous_close, "previous_session": previous_day.isoformat(),
        "as_of": stamp.isoformat(), "quote_kind": kind, "is_stale": stale, "provider": chosen.provider,
        "source_api": chosen.source_api, "fetched_at": chosen.fetched_at.isoformat(),
    }


def published_indices(symbols, now=None):
    """按指数代码读取已发布行情，保留来源和实际行情时间。"""
    now = (now or datetime.now(SHANGHAI)).astimezone(SHANGHAI)
    symbols = set(symbols) - RETIRED_INDICES
    result = []
    with get_session_factory()() as session:
        for dimension_model, minute_model, daily_model in (
            (MainlandIndexDimension, MainlandIndexIntradayBar, MainlandIndexDailyBar),
            (HKIndexDimension, HKIndexIntradayBar, HKIndexDailyBar),
        ):
            dimensions = session.scalars(select(dimension_model).where(
                dimension_model.symbol.in_(symbols),
            ).order_by(dimension_model.symbol)).all()
            for dimension in dimensions:
                row = _published_index(session, dimension, minute_model, daily_model, now)
                if row:
                    result.append(row)
    return result

"""从已发布的日线计算事件窗口收益，缺失交易日不向后顺延。"""
from datetime import timedelta

from sqlalchemy import or_, select

from .models import AStockDailyBar, HKStockDailyBar, MainlandIndexDailyBar, HKIndexDailyBar
from .trading_calendar import SHANGHAI, _calendar, completed_daily_date


def reaction_dates(calendar, published):
    """收盘后发布的事件从下一交易日计算。"""
    day = calendar.date_to_session(published.astimezone(SHANGHAI).date().isoformat(), direction="next")
    if published >= calendar.session_close(day).to_pydatetime():
        day = calendar.next_session(day)
    return [calendar.session_offset(day, n).date() for n in (-1, 0, 2, 4)]


def event_market(session, symbol, cutoff, matches):
    """批量读取同一证券与基准，价格只参与事后对照。"""
    hk = symbol.startswith("HKEX:")
    stock, index, benchmark = ((HKStockDailyBar, HKIndexDailyBar, "HKEX:HSI") if hk else
                               (AStockDailyBar, MainlandIndexDailyBar, "SSE:000300"))
    calendar = _calendar("HKEX" if hk else "CN")
    last = completed_daily_date(symbol, cutoff)
    # 查回历史事件的确切交易日，避免读取无关的整段旧行情。
    dates = [reaction_dates(calendar, event["published"]) for event in matches]
    required = {day for days in dates for day in days if day <= last}

    def prices(model, code):
        stmt = select(model.trade_date, model.close).where(
            model.symbol == code, model.trade_date <= last,
            or_(model.trade_date >= last-timedelta(days=400), model.trade_date.in_(required)),
            model.fetched_at <= cutoff, model.close > 0)
        if model is stock:
            stmt = stmt.where(model.adjust_mode == "none")
        return {day: float(price) for day, price in session.execute(stmt)}

    bars = prices(stock, symbol)
    base = prices(index, benchmark)
    for event, days in zip(matches, dates):
        start, *ends = days
        event["base_date"] = start
        event["returns"] = []
        for day in ends:
            change = 100*(bars[day]/bars[start]-1) if day in bars and start in bars else None
            excess = None
            if change is not None and day in base and start in base:
                excess = round(change - 100*(base[day]/base[start]-1), 2)
            event["returns"].append(dict(day=day, change=round(change, 2) if change is not None else None,
                                         excess=excess, pending=day > last))
    latest = max(bars, default=None)
    return dict(day=latest, close=bars.get(latest), benchmark=benchmark)

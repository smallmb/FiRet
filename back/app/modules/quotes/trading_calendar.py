"""使用两地交易所日历判断开盘前、节假日和实际采集时段。"""

from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

import exchange_calendars

SHANGHAI = ZoneInfo("Asia/Shanghai")


@lru_cache(maxsize=2)
def _calendar(market: str):
    """缓存日历对象，不为每个证券反复生成相同交易日表。"""
    return exchange_calendars.get_calendar("XHKG" if market == "HKEX" else "XSHG")


def session_close_at(symbol: str, day: str) -> datetime:
    """取得该交易日的真实收盘时刻，包括香港半日市。"""
    calendar = _calendar("HKEX" if symbol.startswith("HKEX:") else "CN")
    return calendar.session_close(day).to_pydatetime().astimezone(SHANGHAI)


def previous_session_date(symbol: str, day: str):
    """取得指定交易日的前一交易日，跳过休市日。"""
    calendar = _calendar("HKEX" if symbol.startswith("HKEX:") else "CN")
    return calendar.previous_session(day).date()


def session_context(symbol: str, now: datetime) -> dict:
    """非交易日或开盘前允许上一交易日；开盘后严格使用当天。"""
    now = now.astimezone(SHANGHAI)
    today = now.date()
    market = "HKEX" if symbol.startswith("HKEX:") else "CN"
    calendar = _calendar(market)
    is_session = calendar.is_session(today.isoformat())
    next_day = calendar.date_to_session(today.isoformat(), direction="next")
    if is_session:
        opening = calendar.session_open(next_day).to_pydatetime().astimezone(SHANGHAI)
        closing = calendar.session_close(next_day).to_pydatetime().astimezone(SHANGHAI)
        before_open = now < opening
        if now > closing:
            next_day = calendar.next_session(next_day)
    else:
        before_open = True
    next_open = calendar.session_open(next_day).to_pydatetime().astimezone(SHANGHAI)
    if is_session and next_day.date() == today and calendar.session_has_break(next_day):
        break_start = calendar.session_break_start(next_day).to_pydatetime().astimezone(SHANGHAI)
        break_end = calendar.session_break_end(next_day).to_pydatetime().astimezone(SHANGHAI)
        if break_start <= now < break_end:
            next_open = break_end
    if before_open:
        previous = calendar.previous_session(next_day)
        trade_day = previous.date()
    else:
        trade_day = today
    return {"requested_date": today.isoformat(), "session_date": trade_day.isoformat(),
            "display_mode": "previous_session" if before_open else "today",
            "is_trading_day": bool(is_session), "next_open_at": next_open.isoformat(timespec="seconds"),
            "market_close_at": closing.isoformat(timespec="seconds") if is_session else None}


def collection_window(symbol: str, now: datetime) -> bool:
    """按日历中的午休和半日市判断采集窗口，收盘留一分钟等末根数据。"""
    now = now.astimezone(SHANGHAI)
    calendar = _calendar("HKEX" if symbol.startswith("HKEX:") else "CN")
    day = now.date().isoformat()
    if not calendar.is_session(day):
        return False
    opening = calendar.session_open(day).to_pydatetime()
    closing = calendar.session_close(day).to_pydatetime()
    if not opening <= now <= closing + timedelta(minutes=1):
        return False
    if calendar.session_has_break(day):
        start = calendar.session_break_start(day).to_pydatetime()
        end = calendar.session_break_end(day).to_pydatetime()
        if start + timedelta(minutes=1) < now < end:
            return False
    return True


def quote_market_status(symbol: str, now: datetime) -> str:
    """按证券所属市场的现货日历显示状态，不计入采集任务的收盘宽限。"""
    calendar = _calendar("HKEX" if symbol.startswith("HKEX:") else "CN")
    day = now.astimezone(SHANGHAI).date().isoformat()
    if not calendar.is_session(day):
        return "closed"
    if not calendar.session_open(day) <= now < calendar.session_close(day):
        return "closed"
    if calendar.session_has_break(day) and calendar.session_break_start(day) <= now < calendar.session_break_end(day):
        return "break"
    return "open"


def observed_quote_age(symbol: str, timestamp: datetime, observed: datetime) -> int | None:
    """只计算同一连续交易时段内的报价滞后，排除午休、盘后和历史回补。"""
    if not timestamp.tzinfo or not observed.tzinfo or timestamp > observed:
        return None
    if quote_market_status(symbol, observed) != "open":
        return None
    calendar = _calendar("HKEX" if symbol.startswith("HKEX:") else "CN")
    day = observed.astimezone(SHANGHAI).date().isoformat()
    start = calendar.session_open(day)
    if calendar.session_has_break(day):
        afternoon = calendar.session_break_end(day)
        if observed >= afternoon:
            start = afternoon
    return int((observed - timestamp).total_seconds()) if timestamp >= start else None


def completed_daily_date(symbol: str, now: datetime, *, settlement_minutes: int = 15):
    """Latest session whose close plus settlement delay has passed."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    now = now.astimezone(SHANGHAI)
    calendar = _calendar("HKEX" if symbol.startswith("HKEX:") else "CN")
    day = now.date().isoformat()
    session = calendar.date_to_session(day, direction="previous")
    if now < calendar.session_close(session).to_pydatetime() + timedelta(minutes=settlement_minutes):
        session = calendar.previous_session(session)
    return session.date()

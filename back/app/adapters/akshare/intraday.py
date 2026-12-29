"""适配 AKShare 已核验的内地指数、A 股与港股个股一分钟接口。"""

from datetime import datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from app.adapters.akshare.client import request
from app.adapters.akshare.normalize import _field
from app.adapters.akshare.normalize import _number

SHANGHAI = ZoneInfo("Asia/Shanghai")


def normalize_minutes(records: list[dict[str, Any]], market: str, provider: str) -> list[dict[str, Any]]:
    """清除午休、无效价格与重复时间，保留来源缺失开盘价的事实。"""
    unique = {}
    for row in records:
        raw_time = _field(row, "时间", "day", "datetime", "time")
        try:
            moment = datetime.fromisoformat(str(raw_time).replace("Z", "+00:00"))
            moment = moment.replace(tzinfo=SHANGHAI) if moment.tzinfo is None else moment.astimezone(SHANGHAI)
        except (ValueError, TypeError):
            continue
        clock = moment.time().replace(tzinfo=None)
        morning_end = time(12) if market == "HKEX" else time(11, 30)
        afternoon_end = time(16, 10) if market == "HKEX" else time(15)
        if not (time(9, 30) <= clock <= morning_end or time(13) <= clock <= afternoon_end):
            continue
        close = _number(_field(row, "收盘", "close"))
        high = _number(_field(row, "最高", "high"))
        low = _number(_field(row, "最低", "low"))
        opening = _number(_field(row, "开盘", "open"))
        if provider == "TencentTimeline":
            if close is None or close <= 0:
                continue
            unique[moment] = {"time":moment.isoformat(timespec="seconds"),"open":None,"high":None,"low":None,
                              "close":close,"volume":_number(row.get("volume")),
                              "turnover":_number(row.get("amount")),"average":None}
            continue
        if close is None or high is None or low is None or low <= 0 or not low <= close <= high:
            continue
        if opening is None or opening <= 0 or not low <= opening <= high:
            opening = None
        volume = _number(_field(row, "成交量", "volume")) or 0
        if volume < 0:
            continue
        if market != "HKEX" and provider == "Eastmoney":
            volume *= 100
        unique[moment] = {
            "time": moment.isoformat(timespec="seconds"), "open": opening,
            "high": high, "low": low, "close": close, "volume": volume,
            "turnover": _number(_field(row, "成交额", "amount", "turnover")) or 0,
            "average": _number(_field(row, "均价")),
        }
    return [unique[key] for key in sorted(unique)]


async def fetch_intraday(kind: str, symbol: str, *, target_date: str | None = None) -> tuple[str, str, list[dict[str, Any]]]:
    """分钟请求有硬超时，香港指数不套用港股个股接口。"""
    market, code = symbol.split(":", 1)
    task = ("index_bars_minute_hk" if market == "HKEX" else "index_bars_minute_cn") if kind == "index" else "stock_bars_minute"
    if market == "HKEX":
        provider = "TencentTimeline" if kind == "index" else "Eastmoney"
        api = "stock_hk_hist_min_em"
        if kind == "index":
            api = "tencent_minute_query" if target_date else "tencent_day_query"
    else:
        from app.modules.instruments.codes import INDEX_CODE_BY_SYMBOL
        if kind == "index" and symbol not in INDEX_CODE_BY_SYMBOL:
            raise ValueError("不支持的指数")
        provider, api = "Sina", "stock_zh_a_minute"
    result = await request(task, {"market": market, "code": code, "target_date": target_date,
                                  "provider": provider}, timeout_seconds=30)
    bars = normalize_minutes(result["records"], market, provider)
    if target_date:
        bars = [bar for bar in bars if bar["time"][:10] == target_date]
    if not bars or result["provider"] != provider:
        raise RuntimeError(f"{provider} 未返回有效分钟行情")
    name = "Tencent · timeline" if provider == "TencentTimeline" else f"AKShare · {provider}"
    return name, api, bars

"""Tencent public HK chart adapter; no credentials, explicit units and nulls.

This is an unofficial data source, not a guaranteed exchange feed. Only use
verified symbols and actual source timestamps. No OHLC is synthesized from
a line chart, and index turnover is not treated as share volume.
"""
import re
from datetime import datetime, time
from decimal import Decimal, InvalidOperation

import pandas as pd
import requests

BASE = "https://web.ifzq.gtimg.cn/appstock/app/"
# Initially verify HSI; add other index symbols after inspecting actual payloads.
HK_TIMELINE_INDICES = frozenset({"HKEX:HSI","HKEX:HSTECH","HKEX:HSCEI","HKEX:HSC"})


def _payload(code, endpoint, params):
    if not re.fullmatch(r"[A-Z0-9]{1,12}", code):
        raise ValueError("invalid HK ticker")
    ticker = "hk"+code
    with requests.get(BASE+endpoint, params=params, timeout=15) as response:
        response.raise_for_status()
        body = response.json()
    if body.get("code") != 0 or not isinstance(body.get("data"), dict):
        raise ValueError("Tencent returned no chart")
    data = body["data"].get(ticker)
    if not isinstance(data, dict):
        raise ValueError("Tencent ticker not present")
    return data


def parse_timeline(data, *, index=False):
    """Convert cumulative quantities to deltas, retaining actual source minute."""
    day = datetime.strptime(str(data["date"]), "%Y%m%d").date()
    points = {}
    for raw in data.get("data", []):
        try:
            clock, close, cumulative, amount = raw.split()[:4]
            minute = datetime.strptime(clock, "%H%M").time()
            if not (time(9,30) <= minute <= time(12) or time(13) <= minute <= time(16,10)):
                continue
            price, vol, money = map(Decimal,(close,cumulative,amount))
            if not all(v.is_finite() for v in (price,vol,money)) or price <= 0 or min(vol,money) < 0:
                continue
            points[minute] = (price,vol,money)
        except (ValueError,TypeError,InvalidOperation):
            continue
    result = []
    previous_volume = previous_amount = Decimal(0)
    previous_minute = None
    for minute,(price,vol,money) in sorted(points.items()):
        # At the opening observation cumulative quantity is meaningful. Gaps
        # span multiple minutes; do not attribute their volume to a single minute.
        contiguous = (minute == time(9,30) if previous_minute is None else
                      (datetime.combine(day,minute)-datetime.combine(day,previous_minute)).total_seconds()==60)
        volume = vol-previous_volume if contiguous and vol>=previous_volume and not index else None
        amount = money-previous_amount if contiguous and money>=previous_amount else None
        result.append({"time":datetime.combine(day,minute).isoformat(),"close":float(price),
                       "open":None,"high":None,"low":None,"volume":float(volume) if volume is not None else None,
                       "amount":float(amount) if amount is not None else None})
        previous_volume,previous_amount,previous_minute=vol,money,minute
    return result


def timeline_frame(code, *, index=False):
    if index and "HKEX:"+code not in HK_TIMELINE_INDICES:
        raise ValueError("unverified HK index timeline")
    data = _payload(code, "minute/query", {"code":"hk"+code})
    return pd.DataFrame(parse_timeline(data["data"], index=index))


def recent_index_minutes(code: str) -> pd.DataFrame:
    """启动补采使用腾讯同一行情的多日接口，每个交易日独立计算累计成交额差值。"""
    if "HKEX:" + code not in HK_TIMELINE_INDICES:
        raise ValueError("不支持的香港指数")
    days = _payload(code, "day/query", {"code": "hk" + code}).get("data")
    if not isinstance(days, list):
        raise ValueError("港股指数历史分钟结构无效")
    return pd.DataFrame([row for day in days for row in parse_timeline(day, index=True)])

"""批量补采与 AKShare 腾讯日线共用相同的主源和单位口径。"""
from datetime import date
from math import isfinite

import httpx

URL = "https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get"


async def fetch_recent_daily(client: httpx.AsyncClient, symbol: str, target: date) -> list[dict]:
    """只请求近期不复权行情，严格过滤未结算交易日及异常数值。"""
    exchange, code = symbol.split(":")
    ticker = {"SSE": "sh", "SZSE": "sz", "BSE": "bj"}[exchange] + code
    response = await client.get(URL, params={"param": f"{ticker},day,,,10,"})
    response.raise_for_status()
    candles = response.json()["data"][ticker]["day"]
    factor = 1 if ticker.startswith(("sh688", "sh689")) else 100
    result = []
    for candle in candles:
        try:
            day = date.fromisoformat(candle[0])
            opening, close, high, low, volume = map(float, candle[1:6])
            # 此接口提供万元成交额，不能将换手率作为成交额使用。
            amount = float(candle[8]) * 10000
        except (IndexError, TypeError, ValueError):
            continue
        if not all(map(isfinite, (opening, close, high, low, volume, amount))) or min(volume, amount) < 0:
            continue
        if day > target or not 0 < low <= min(opening, close) <= max(opening, close) <= high:
            continue
        result.append(dict(symbol=symbol, trade_date=day, adjust_mode="none", currency="CNY",
                           open=opening, close=close, high=high, low=low, volume=volume * factor,
                           volume_unit="share", turnover=amount, provider="Tencent",
                           source_api="newfqkline/get:day:unadjusted"))
    return result

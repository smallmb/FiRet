"""公开日线与中债收益率适配，保留行情时间与数据来源。"""
import asyncio
import re
from datetime import datetime, timedelta, timezone

import httpx

GROUPS = {
    "currencies": {"EURUSD=X": "欧元 / 美元", "GBPUSD=X": "英镑 / 美元", "JPY=X": "美元 / 日元",
                   "AUDUSD=X": "澳元 / 美元", "CNY=X": "美元 / 人民币", "HKD=X": "美元 / 港元"},
    "energy": {"CL=F": "WTI原油", "BZ=F": "布伦特原油", "NG=F": "天然气"},
    "metals": {"GC=F": "黄金", "SI=F": "白银", "HG=F": "铜"},
}


async def daily(client, symbol, name, group):
    """仅使用已超过十五分钟的日线，缺失字段保持为空。"""
    response = await client.get("https://query1.finance.yahoo.com/v8/finance/chart/" + symbol,
                                params={"range": "1mo", "interval": "1d"})
    response.raise_for_status()
    raw = response.json()["chart"]["result"][0]
    quote = raw["indicators"]["quote"][0]
    cutoff = datetime.now(timezone.utc).timestamp() - 900
    # 最新日线盘中会更新，须同时检查最后成交时间。
    times = raw["timestamp"]
    bars = []
    for i, stamp in enumerate(times):
        at = max(stamp, raw["meta"].get("regularMarketTime") or stamp) if i == len(times)-1 else stamp
        if at <= cutoff and quote["close"][i] is not None:
            bars.append({"time": datetime.fromtimestamp(at, timezone.utc).isoformat(),
                         **{key: quote[key][i] for key in ("open", "high", "low", "close")}})
    if len(bars) < 2:
        return None
    return {"symbol": symbol, "name": name, "group": group, "currency": raw["meta"].get("currency"),
            "bars": bars, "source": "Yahoo Finance"}


async def yields(client, days):
    """取目标日及此前两周内最后一条国债曲线，避免节假日填值。"""
    target = datetime.now(timezone(timedelta(hours=8))).date() - timedelta(days=days)
    response = await client.get("https://yield.chinabond.com.cn/cbweb-pbc-web/pbc/historyQuery",
        params={"startDate": str(target-timedelta(days=14)), "endDate": str(target),
                "gjqx": 0, "qxId": "hzsylqx", "locale": "zh_CN"})
    response.raise_for_status()
    rows = []
    for tr in re.findall(r"<tr.*?</tr>", response.content.decode("utf8"), re.S):
        fields = re.sub(r"<[^>]*>", " ", tr).split()
        if len(fields) == 10 and fields[0] == "中债国债收益率曲线" and fields[1] <= str(target):
            rows.append({"date": fields[1], "days": days, "values": list(map(float, fields[2:]))})
    return max(rows, key=lambda row: row["date"], default=None)


async def read_market(group):
    """一个来源失败时仍返回其余品种。"""
    async with httpx.AsyncClient(timeout=8, headers={"User-Agent": "Mozilla/5.0"}) as client:
        if group == "yield":
            jobs = [yields(client, days) for days in (0, 30, 365)]
        else:
            keys = ("energy", "metals") if group == "futures" else (group,)
            jobs = [daily(client, code, name, key) for key in keys for code, name in GROUPS[key].items()]
        rows = await asyncio.gather(*jobs, return_exceptions=True)
        return [row for row in rows if isinstance(row, dict)]

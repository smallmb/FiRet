"""读取腾讯带交易时点的沪深北及港股报价，价格与时间取自同一记录。"""

from datetime import datetime
import re

import httpx

from app.modules.quotes.trading_calendar import SHANGHAI
from app.adapters.akshare.normalize import _quote_records


def parse_tencent_quotes(text: str) -> list[dict]:
    """腾讯第 30 项为交易时间；普通沪深成交量为手，科创板为股，成交额为万元。"""
    result = []
    for code, body in re.findall(r'v_((?:(?:sh|sz|bj)\d{6}|hk\d{5}))="([^"]*)"', text):
        fields = body.split("~")
        if len(fields) < 38:
            continue
        try:
            hk = code.startswith("hk")
            timestamp = datetime.strptime(fields[30], "%Y/%m/%d %H:%M:%S" if hk else "%Y%m%d%H%M%S").replace(tzinfo=SHANGHAI)
            row = {
                "code": code, "name": fields[1], "price": float(fields[3]),
                "previous_close": float(fields[4]), "open": float(fields[5]),
                # 科创板原始成交量已经是股，按普通股票换算会放大一百倍。
                "volume": float(fields[6]) * (1 if hk or code.startswith(("sh688", "sh689")) else 100),
                "turnover": float(fields[37]) * (1 if hk else 10000),
                "change": float(fields[31]), "change_percent": float(fields[32]),
                "high": float(fields[33]), "low": float(fields[34]),
                "datetime": timestamp.isoformat(timespec="seconds"),
            }
        except (ValueError, IndexError):
            continue
        if row["price"] > 0:
            result.extend(_quote_records([row], "HKEX" if hk else "CN"))
    return result


def parse_sina_quotes(text: str) -> list[dict]:
    """新浪逐股报价分别提供日期与时间，成交量为股、成交额为元。"""
    result = []
    for code, body in re.findall(r'hq_str_((?:sh|sz|bj)\d{6})="([^"]*)"', text):
        fields = body.split(",")
        if len(fields) < 32:
            continue
        try:
            timestamp = datetime.fromisoformat(f"{fields[30]}T{fields[31]}").replace(tzinfo=SHANGHAI)
            price, previous = float(fields[3]), float(fields[2])
            if price <= 0 or previous <= 0:
                continue
            row = {
                "code": code, "name": fields[0], "price": price,
                "previous_close": previous, "open": float(fields[1]),
                "high": float(fields[4]), "low": float(fields[5]),
                "volume": float(fields[8]), "turnover": float(fields[9]),
                "change": price - previous, "change_percent": (price / previous - 1) * 100,
                "datetime": timestamp.isoformat(timespec="seconds"),
            }
        except (ValueError, IndexError):
            continue
        result.extend(_quote_records([row], "CN"))
    return result


async def fetch_timestamped_quotes(symbols: list[str], *, client: httpx.AsyncClient | None = None) -> list[tuple[str, str, list[dict]]]:
    """批量请求带交易时间的腾讯报价，缺失证券留待下轮采集。"""
    if client is None:
        async with httpx.AsyncClient(timeout=8, headers={"Referer": "https://gu.qq.com"}) as shared:
            return await fetch_timestamped_quotes(symbols, client=shared)
    codes = {
        symbol: {"SSE": "sh", "SZSE": "sz", "BSE": "bj", "HKEX": "hk"}[symbol.split(":")[0]] + symbol.split(":")[1]
        for symbol in dict.fromkeys(symbols)
        if re.fullmatch(r"(?:(?:SSE|SZSE|BSE):\d{6}|HKEX:\d{5})", symbol)
    }
    if len(codes) > 100:
        raise ValueError("带时间戳的报价每批最多 100 只")
    if not codes:
        return []
    base = "https://qt.gtimg.cn/q="
    response = await client.get(base + ",".join(codes.values()))
    response.raise_for_status()
    rows = [row for row in parse_tencent_quotes(response.content.decode("gb18030", errors="replace"))
            if row["symbol"] in codes]
    if not rows:
        raise RuntimeError(f"带交易时间的来源缺少 {len(codes)} 只股票")
    return [("Tencent", base, rows)]

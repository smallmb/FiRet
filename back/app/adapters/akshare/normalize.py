"""Normalize provider fields without importing the HTTP application."""
import math,re
from datetime import datetime,timedelta,timezone
from typing import Any
from app.modules.instruments.codes import INDEX_SYMBOLS,_market_code,_stock_currency

def _number(value: Any) -> float | None:
    """把来源中的数字、百分比文本或空值统一成有限浮点数。"""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    text = str(value).strip().replace(",", "").replace("%", "")
    if not text or text.lower() in {"nan", "none", "null", "--", "-"}:
        return None
    try:
        number = float(text)
        return number if math.isfinite(number) else None
    except ValueError:
        return None

def _field(row: dict[str, Any], *names: str) -> Any:
    """按常见中文或英文列名读取首个存在的字段。"""
    lowered = {str(key).strip().lower(): value for key, value in row.items()}
    for name in names:
        value = lowered.get(name.lower())
        if value is not None:
            return value
    return None

def _provider_time(row: dict[str, Any]) -> str | None:
    """从行情记录提取来源自带的日期或时间。"""
    day = _field(row, "日期", "date", "交易日期")
    moment = _field(row, "日期时间", "时间", "time", "ticktime", "datetime")
    if moment:
        return str(moment).strip().replace("/", "-")[:32] or None
    if day:
        return str(day).strip()[:10] or None
    return None

def _quote_records(records: list[dict[str, Any]], market: str) -> list[dict[str, Any]]:
    """把 AKShare 的 A 股或港股行转换为前端统一行情格式。"""
    result: list[dict[str, Any]] = []
    for row in records:
        normalized = _market_code(_field(row, "代码", "code", "symbol", "ticker"), "HK" if market == "HKEX" else "CN")
        if not normalized:
            continue
        exchange, code, symbol = normalized
        if (market == "HKEX") != (exchange == "HKEX"):
            continue
        price = _number(_field(row, "最新价", "现价", "最新", "trade", "lasttrade", "price", "close", "zxj"))
        if price is None:
            continue
        result.append({
            "code": code,
            "symbol": symbol,
            "name": str(_field(row, "名称", "name", "中文名称") or code).strip(),
            "market": exchange,
            "price": price,
            "change": _number(_field(row, "涨跌额", "涨跌", "pricechange", "change", "change_abs", "zd")) or 0.0,
            "change_percent": _number(_field(row, "涨跌幅", "changepercent", "change_percent", "pct_chg", "zdf")) or 0.0,
            "volume": _number(_field(row, "成交量", "volume", "vol")) or 0.0,
            "turnover": _number(_field(row, "成交额", "amount", "turnover")) or 0.0,
            "open": _number(_field(row, "今开", "open")),
            "high": _number(_field(row, "最高", "high")),
            "low": _number(_field(row, "最低", "low")),
            "previous_close": _number(_field(row, "昨收", "昨收价", "settlement", "prevclose", "previous_close")),
            "currency": _stock_currency(exchange, code),
            "as_of": _provider_time(row),
        })
    return list({item["symbol"]: item for item in result}.values())

def _index_records(records: list[dict[str, Any]], market: str) -> list[dict[str, Any]]:
    """读取大陆或香港指数报价，大陆只保留市场页当前展示的指数。"""
    result: list[dict[str, Any]] = []
    for row in records:
        raw_code = _field(row, "代码", "code", "symbol", "ticker")
        name = str(_field(row, "名称", "name", "中文名称") or "").strip()
        if market == "HKEX":
            code = re.sub(r"[^A-Z0-9]", "", str(raw_code or "").upper())
            if not code:
                code = re.sub(r"[^A-Z0-9]", "", name.upper())
            if not code:
                continue
            symbol = f"HKEX:{code}"
            exchange = "HKEX"
        else:
            digits = re.sub(r"\D", "", str(raw_code or ""))
            if len(digits) < 6:
                continue
            code = digits[-6:]
            symbol = INDEX_SYMBOLS.get(code, "")
            if not symbol:
                continue
            exchange = symbol.split(":", 1)[0]
        price = _number(_field(row, "最新价", "现价", "最新", "trade", "lasttrade", "price", "close", "zxj"))
        if price is None:
            continue
        result.append({
            "code": code,
            "symbol": symbol,
            "name": name or code,
            "market": exchange,
            "price": price,
            "change": _number(_field(row, "涨跌额", "涨跌", "pricechange", "change", "change_abs", "zd")) or 0.0,
            "change_percent": _number(_field(row, "涨跌幅", "changepercent", "change_percent", "pct_chg", "zdf")) or 0.0,
            "volume": _number(_field(row, "成交量", "volume", "vol")) or 0.0,
            "turnover": _number(_field(row, "成交额", "amount", "turnover")) or 0.0,
            "currency": "HKD" if exchange == "HKEX" else "CNY",
            "as_of": _provider_time(row),
        })
    return list({item["symbol"]: item for item in result}.values())

def _bar_time(value: Any) -> str | int | None:
    """统一日线日期与分钟时间，保留已有的秒级时间戳。"""
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        return int(value / 1000) if value > 100_000_000_000 else int(value)
    if value is None:
        return None
    text = str(value).strip().replace("/", "-")
    if not text:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", text) else None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone(timedelta(hours=8)))
    return parsed.isoformat(timespec="seconds")

def _bar_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """仅保留有完整 OHLC 的真实行情记录。"""
    result: list[dict[str, Any]] = []
    for row in records:
        moment = _bar_time(_field(row, "日期", "date", "时间", "time", "datetime"))
        opening = _number(_field(row, "开盘", "open"))
        high = _number(_field(row, "最高", "high"))
        low = _number(_field(row, "最低", "low"))
        close = _number(_field(row, "收盘", "close", "最新价", "latest", "trade"))
        if moment is None or None in (opening, high, low, close):
            continue
        result.append({
            "time": moment,
            "open": opening,
            "high": high,
            "low": low,
            "close": close,
            "volume": _number(_field(row, "成交量", "volume", "vol")) or 0.0,
            "turnover": _number(_field(row, "成交额", "amount", "turnover")) or 0.0,
        })
    unique = {str(item["time"]): item for item in result}
    return [unique[key] for key in sorted(unique)]

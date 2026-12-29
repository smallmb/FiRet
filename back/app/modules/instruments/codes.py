"""Canonical security identifiers, currencies and supported index catalog."""
import re
from typing import Any

# 已下线指数仍有历史数据，旧链接、订阅及补采任务均需排除。
RETIRED_INDICES = frozenset({"CSI:930050"})

INDEX_SYMBOLS = {
    "000001": "SSE:000001",
    "399001": "SZSE:399001",
    "399106": "SZSE:399106",
    "000852": "SSE:000852",
    "000002": "SSE:000002",
    "000132": "SSE:000132",
    "000300": "SSE:000300",
    "000985": "SSE:000985",
    "000044": "SSE:000044",
}

INDEX_CODE_BY_SYMBOL = {symbol: code for code, symbol in INDEX_SYMBOLS.items()}

def _market_code(raw_value: Any, default_market: str = "CN") -> tuple[str, str, str] | None:
    """把 A 股或港股代码转换为 SSE、SZSE、BSE、HKEX 统一代码。"""
    raw = str(raw_value or "").strip().upper()
    if not raw:
        return None
    if ":" in raw:
        exchange, raw = raw.split(":", 1)
        exchange = {"SH": "SSE", "SZ": "SZSE", "BJ": "BSE", "HK": "HKEX"}.get(exchange, exchange)
        if exchange not in {"SSE", "SZSE", "BSE", "HKEX"}:
            return None
        prefix = exchange
        default_market = "HK" if exchange == "HKEX" else "CN"
    else:
        prefix = ""
    for candidate in ("SSE", "SZSE", "BSE", "HKEX", "SH", "SZ", "BJ", "HK"):
        if raw.startswith(candidate):
            prefix = candidate
            raw = raw[len(candidate):]
            break
    raw = raw.split(".", 1)[0].strip()
    digits = re.sub(r"\D", "", raw)
    if default_market == "HK" or prefix in {"HKEX", "HK"}:
        if not digits or len(digits) > 5:
            return None
        code = digits.zfill(5)
        return "HKEX", code, f"HKEX:{code}"
    if len(digits) != 6:
        return None
    code = digits
    if prefix in {"SSE", "SH"}:
        exchange = "SSE"
    elif prefix in {"SZSE", "SZ"}:
        exchange = "SZSE"
    elif prefix in {"BSE", "BJ"}:
        exchange = "BSE"
    elif code.startswith(("60", "68", "69")):
        exchange = "SSE"
    elif code.startswith(("00", "30")):
        exchange = "SZSE"
    elif code.startswith(("4", "8", "9")):
        exchange = "BSE"
    else:
        return None
    return exchange, code, f"{exchange}:{code}"

def _stock_currency(exchange: str, code: str) -> str:
    """按港交所代码分配规则识别人民币、美元柜台，保留原币价格。"""
    if exchange != "HKEX":
        return "CNY"
    number = int(code)
    # 依据港交所 2026 年代码分配表，不能把所有香港上市标的一律标为港元。
    if 80000 <= number <= 89999:
        return "CNY"
    if 9000 <= number <= 9599 or 9700 <= number <= 9849 or 10900 <= number <= 10999 or 41500 <= number <= 41599:
        return "USD"
    return "HKD"

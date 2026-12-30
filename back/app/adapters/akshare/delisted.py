"""从交易所公开通道（通过 AkShare）拉取 A 股已终止上市/退市股票名单。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import logging
from typing import Any

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class DelistedRecord:
    """标准化后的退市证券记录。"""

    symbol: str
    code: str
    market: str
    name: str
    delisted_at: date | None
    source: str


def _parse_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text or text.lower() in {"nan", "nat", "none", "-", "--"}:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    return None


def _normalize_code(raw: Any) -> str | None:
    text = str(raw or "").strip()
    if "." in text:
        text = text.split(".", 1)[0]
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits or len(digits) > 6:
        return None
    return digits.zfill(6)


def _extract_rows(df: Any, market: str, source: str) -> list[DelistedRecord]:
    if df is None or getattr(df, "empty", True):
        return []
    cols = [str(c) for c in df.columns]
    code_col = next((c for c in cols if "代码" in c), cols[0])
    name_col = next((c for c in cols if "简称" in c or "名称" in c), cols[1] if len(cols) > 1 else code_col)
    date_col = next((c for c in cols if "终止" in c or "暂停" in c or "退市" in c), None)

    records: list[DelistedRecord] = []
    for row in df.to_dict("records"):
        code = _normalize_code(row.get(code_col))
        if not code:
            continue
        name = str(row.get(name_col) or code).strip()
        delisted_at = _parse_date(row.get(date_col)) if date_col else None
        records.append(
            DelistedRecord(
                symbol=f"{market}:{code}",
                code=code,
                market=market,
                name=name,
                delisted_at=delisted_at,
                source=source,
            )
        )
    return records


def fetch_a_share_delisted() -> tuple[list[DelistedRecord], list[str]]:
    """拉取上交所与深交所官方退市名单，单个交易所异常时保留另一交易所结果。"""
    import akshare as ak

    sources: tuple[tuple[str, str, Any], ...] = (
        ("SSE", "akshare:stock_info_sh_delist", lambda: ak.stock_info_sh_delist(symbol="全部")),
        ("SZSE", "akshare:stock_info_sz_delist", lambda: ak.stock_info_sz_delist(symbol="终止上市公司")),
    )
    by_symbol: dict[str, DelistedRecord] = {}
    errors: list[str] = []

    for market, source_name, fetcher in sources:
        try:
            df = fetcher()
            for rec in _extract_rows(df, market, source_name):
                existing = by_symbol.get(rec.symbol)
                if existing is None or (existing.delisted_at is None and rec.delisted_at is not None):
                    by_symbol[rec.symbol] = rec
        except Exception as exc:
            LOGGER.warning("拉取 %s 退市名单失败: %s: %s", market, type(exc).__name__, exc)
            errors.append(f"{market}:{type(exc).__name__}")

    return list(by_symbol.values()), errors

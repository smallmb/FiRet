"""证券详情动态数据，按证券和模块隔离缓存，避免重复访问来源。"""

from datetime import datetime, timedelta
from functools import lru_cache
import logging
from threading import Lock
from time import monotonic
from zoneinfo import ZoneInfo

from app.adapters import eastmoney_research as provider, stock_analysis

LOGGER = logging.getLogger(__name__)
SHANGHAI = ZoneInfo("Asia/Shanghai")


def eps_estimates(rows):
    """逐财年按机构取最后一份有效预测，避免同一机构被重复计入。"""
    latest = {}
    for row in sorted(rows, key=lambda r: (r["date"], r["id"]), reverse=True):
        for year, value in row["eps"].items():
            latest.setdefault(year, {}).setdefault(row["org_id"], value)
    return [{"year": year, "count": len(values), "low": min(values.values()),
             "high": max(values.values()), "mean": sum(values.values()) / len(values)}
            for year, values in sorted(latest.items())]


def employee_changes(records, today):
    """严格比较上一年同一报告日，不跨缺失年份，也不把季度变化误作同比。"""
    counts = {day: count for day, count in records if day <= today and count > 0}
    result = []
    for day in sorted(counts, reverse=True):
        try:
            previous = counts.get(day.replace(year=day.year - 1))
        except ValueError:
            previous = None  # 闰日没有同日对照。
        delta = counts[day] - previous if previous else None
        result.append({"period": day.isoformat(), "count": counts[day], "change": delta,
                       "change_percent": round(delta * 100 / previous, 2) if previous else None})
    return result


@lru_cache(maxsize=512)
def _slot(symbol, section):
    """缓存仅在进程内保留，失败短暂退避，次日重新计算研报窗口。"""
    return Lock(), {}


def research(symbol, section):
    exchange = symbol.split(":")[0]
    if section in {"filings", "segments", "eps-estimates"} and exchange == "HKEX":
        return {"symbol": symbol, "status": "unsupported"}
    if section in {"employee-history", "analyst-ratings"} and exchange not in stock_analysis.EXCHANGES:
        return {"symbol": symbol, "status": "unsupported"}
    lock, cache = _slot(symbol, section)
    with lock:
        now = datetime.now(SHANGHAI)
        today = now.date()
        if cache.get("day") == today and cache["expires"] > monotonic():
            return cache["payload"]
        payload = {"symbol": symbol, "source": "东方财富"}
        try:
            if section == "analyst-ratings":
                # 评级只能来自独立的月度评级表；空表或超时都不能改用报告投票。
                payload.update(source="Stock Analysis", method="monthly")
                url, rows = stock_analysis.monthly_ratings(symbol)
                months = sorted((row for row in rows if row["month"] <= today.isoformat()[:7]),
                                key=lambda row: row["month"], reverse=True)
                payload.update(source_url=url,
                               months=months, counts=months[0]["counts"] if months else {})
            elif section == "employee-history":
                url, rows = stock_analysis.employee_history(symbol)
                payload.update(source="Stock Analysis", source_url=url, items=employee_changes(rows, today))
            elif section == "eps-estimates":
                start = today - timedelta(days=89)
                payload.update(items=eps_estimates(provider.reports(symbol, start, today)),
                               start=start.isoformat(), end=today.isoformat())
            elif section == "segments":
                payload.update(items=provider.segments(symbol))
            elif section == "filings":
                payload.update(items=provider.filings(symbol))
            elif section == "employees":
                payload["employee_count"] = provider.employees(symbol)
            else:
                raise ValueError("不支持的栏目")
            payload["status"] = "ok" if payload.get("items") or payload.get("employee_count") or payload.get("months") else "empty"
            payload["fetched_at"] = datetime.now(SHANGHAI).isoformat(timespec="seconds")
        except Exception as exc:
            LOGGER.warning("证券资料读取失败 %s %s %s", symbol, section, type(exc).__name__)
            payload["status"] = "unavailable"
        ttl = 15 if payload["status"] == "unavailable" else 1800
        cache.update(day=today, expires=monotonic()+ttl, payload=payload)
        return payload

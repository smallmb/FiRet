"""东方财富公开的公司资料和机构研报查询。"""

from datetime import date
from decimal import Decimal
import math
import re

import httpx


def _get(url, **params):
    """限制响应等待时间，失败与真实空集合分开处理。"""
    response = httpx.get(url, params=params, timeout=6)
    response.raise_for_status()
    return response.json()


def _dataset(report, columns, symbol, **params):
    exchange, code = symbol.split(":")
    suffix = {"SSE": "SH", "SZSE": "SZ", "BSE": "BJ", "HKEX": "HK"}[exchange]
    security = f"{code}.{suffix}"
    condition = f'(SECUCODE="{security}")'
    hk = exchange == "HKEX"
    base = "https://datacenter.eastmoney.com/securities" if hk else "https://datacenter-web.eastmoney.com"
    raw = _get(base + "/api/data/v1/get", reportName=report, columns=columns, filter=condition,
               source="F10" if hk else "WEB", client="PC" if hk else "WEB", **params)
    if not raw.get("success"):
        if raw.get("code") == 9201:
            return []
        raise ValueError("东方财富数据集不可用")
    return [row for row in raw["result"]["data"] if row.get("SECUCODE") == security]


def employees(symbol):
    """资料页没有员工统计期，不将采集时间解释为年末日期。"""
    report = "RPT_HKF10_INFO_ORGPROFILE" if symbol.startswith("HKEX:") else "RPT_F10_BASIC_ORGINFO"
    rows = _dataset(report, "SECUCODE,EMP_NUM", symbol)
    if not rows or rows[0].get("EMP_NUM") is None:
        return None
    number = Decimal(str(rows[0]["EMP_NUM"]))
    return int(number) if number > 0 and number == number.to_integral_value() else None


def reports(symbol, start: date, end: date):
    """仅提取有明确机构、证券和财年的每股收益预测，不读取评级或点评。"""
    code = symbol.split(":")[1]
    response = _get("https://reportapi.eastmoney.com/report/list", code=code, qType=0,
                    beginTime=start.isoformat(), endTime=end.isoformat(), pageSize=500, pageNo=1)
    result = []
    for row in response["data"]:
        published = str(row.get("publishDate", ""))[:10]
        org = row.get("orgSName") or row.get("orgName")
        if row.get("stockCode") != code or not org:
            continue
        try:
            if not start <= date.fromisoformat(published) <= end:
                continue
        except ValueError:
            continue
        ref = row.get("infoCode") or ""
        # 相对预测年份按研报发布日期计算，跨年查询时仍对应原来的财年。
        estimates = {}
        for offset, key in enumerate(("predictThisYearEps", "predictNextYearEps", "predictNextTwoYearEps")):
            try:
                value = float(row.get(key))
            except (TypeError, ValueError):
                continue
            if math.isfinite(value):
                estimates[str(int(published[:4]) + offset)] = value
        if estimates:
            result.append({"id": ref, "eps": estimates, "org_id": row.get("orgCode") or org,
                           "date": published})
    return result


def filings(symbol: str) -> list[dict]:
    """限于公告接口可核验的大陆证券，保留公告日，不派生盘中发布时间。"""
    market, code = symbol.split(":")
    if market not in {"SSE", "SZSE", "BSE"} or not re.fullmatch(r"\d{6}", code):
        raise ValueError("不支持的公告市场")
    payload = _get("https://np-anotice-stock.eastmoney.com/api/security/ann",
                   sr=-1, page_size=50, page_index=1, ann_type="A", stock_list=code)
    if not payload.get("success"):
        raise ValueError("公告接口不可用")
    items = {}
    for item in payload["data"]["list"]:
        ref = str(item.get("art_code", ""))
        if not re.fullmatch(r"AN\d+", ref) or not item.get("title"):
            continue
        if not any(c.get("stock_code") == code for c in item.get("codes") or []):
            continue
        try:
            day = date.fromisoformat(str(item.get("notice_date"))[:10])
        except ValueError:
            continue
        items[ref] = {"title": item["title"], "date": day.isoformat(),
                      "category": " · ".join(c["column_name"] for c in item.get("columns") or []
                                             if c.get("column_name")),
                      "url": f"https://data.eastmoney.com/notices/detail/{code}/{ref}.html"}
    return list(items.values())


def segments(symbol: str) -> list[dict]:
    """按披露报告期拆分业务，行业、产品与地区为独立口径。"""
    market, code = symbol.split(":")
    prefix = {"SSE": "SH", "SZSE": "SZ", "BSE": "BJ"}[market]
    raw = _get("https://emweb.securities.eastmoney.com/PC_HSF10/BusinessAnalysis/PageAjax",
               code=prefix + code)
    groups = {"1": "行业", "2": "产品", "3": "地区"}
    items = []
    for row in raw["zygcfx"]:
        group = groups.get(str(row.get("MAINOP_TYPE")))
        if not group or not row.get("ITEM_NAME") or row.get("SECUCODE") != f"{code}.{prefix}":
            continue
        try:
            period = date.fromisoformat(str(row["REPORT_DATE"])[:10])
            income = float(row["MAIN_BUSINESS_INCOME"])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(income):
            items.append({"period": period.isoformat(), "group": group,
                          "name": row["ITEM_NAME"], "income": income})
    return items

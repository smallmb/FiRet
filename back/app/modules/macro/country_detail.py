"""中国经济详情页的分类目录和本地宏观指标查询。"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import bindparam, text

from app.platform.database import get_engine


# 分类代码与 TradingView 中国经济详情页的查询参数保持一致。
CATEGORIES = (
    {"code": "gdp", "name": "GDP"},
    {"code": "lbr", "name": "劳动"},
    {"code": "prce", "name": "价格"},
    {"code": "hlth", "name": "健康"},
    {"code": "mny", "name": "金钱"},
    {"code": "trd", "name": "交易"},
    {"code": "gov", "name": "政府"},
    {"code": "bsnss", "name": "商业"},
    {"code": "cnsm", "name": "消费者"},
    {"code": "hse", "name": "住宅"},
    {"code": "txs", "name": "税收"},
    {"code": "enrg", "name": "能源"},
    {"code": "clmt", "name": "气候"},
)

# 只将数据库已经有序列的指标放入相应分类，空分类由前端显示明确空状态。
CATEGORY_CODES = {
    "gdp": (
        "gni_annual",
        "gdp",
        "gdp_annual",
        "gdp_yoy",
        "gdp_nominal_yoy",
        "gdp_per_capita",
        "manufacturing_gdp",
        "service_gdp",
        "construction_gdp",
        "transport_gdp",
        "agriculture_gdp",
    ),
    "lbr": (
        "employment",
        "registered_unemployment",
        "registered_unemployment_rate",
        "unemployment",
        "average_wage",
    ),
    "prce": ("cpi_index", "cpi_yoy", "cpi_mom", "ppi_yoy"),
    "hlth": (),
    "mny": ("lpr1", "lpr5"),
    "trd": (),
    "gov": (
        "gov_revenue",
        "gov_budget_revenue",
        "gov_budget_spending",
        "gov_budget_balance",
        "central_debt_balance",
        "central_debt_gdp",
    ),
    "bsnss": (),
    "cnsm": (),
    "hse": (),
    "txs": ("tax", "tax_yoy"),
    "enrg": (),
    "clmt": (),
}

# 顶部六张摘要卡使用已有宏观序列；贸易差额尚无本地入库序列。
SUMMARY_METRICS = (
    {"key": "gdp_yoy", "code": "gdp_yoy", "name": "GDP增长", "unit": "%"},
    {"key": "lpr1", "code": "lpr1", "name": "1年期LPR", "unit": "%"},
    {"key": "cpi_yoy", "code": "cpi_yoy", "name": "CPI同比", "unit": "%"},
    {"key": "unemployment", "code": "unemployment", "name": "城镇调查失业率", "unit": "%"},
    {"key": "trade_balance", "code": "trade_balance", "name": "贸易差额", "unit": "USD"},
    {
        "key": "central_debt_gdp",
        "code": "central_debt_gdp",
        "name": "中央财政债务/GDP",
        "unit": "%",
    },
)


def _isoformat(value: Any) -> str | None:
    """将数据库日期时间转换为可直接传给前端的 ISO 字符串。"""
    return value.isoformat() if isinstance(value, (date, datetime)) else None


def _serialize_point(row: Any) -> dict[str, Any]:
    """将一条宏观观测转换为接口数据格式。"""
    return {
        "period_end": _isoformat(row["period_end"]),
        "period_label": row["period_label"],
        "value": float(row["value"]) if isinstance(row["value"], Decimal) else row["value"],
        "fetched_at": _isoformat(row["fetched_at"]),
    }


def get_china_economy_detail(category: str) -> dict[str, Any]:
    """查询六张趋势摘要卡和一个经济分类的最新、上一期及历史数据。"""
    if category not in CATEGORY_CODES:
        raise ValueError(f"不支持的经济指标分类：{category}")

    category_codes = CATEGORY_CODES[category]
    summary_codes = tuple(dict.fromkeys(metric["code"] for metric in SUMMARY_METRICS))
    query_codes = tuple(dict.fromkeys((*category_codes, *summary_codes)))
    rows_by_code: dict[str, list[Any]] = {code: [] for code in query_codes}

    if query_codes:
        statement = text(
            """SELECT d.code, d.name, d.unit, d.frequency, d.source_api,
                      o.period_end, o.period_label, o.value, o.fetched_at
                 FROM dim_macro_indicator d
                 JOIN fact_macro_observation o USING (code)
                WHERE d.code IN :codes
                ORDER BY d.code, o.period_end"""
        ).bindparams(bindparam("codes", expanding=True))
        with get_engine().connect() as connection:
            rows = connection.execute(statement, {"codes": query_codes}).mappings().all()
        for row in rows:
            rows_by_code.setdefault(row["code"], []).append(row)

    def indicator_record(code: str) -> dict[str, Any] | None:
        """按周期升序组装一项指标的来源、最新值和历史序列。"""
        observations = rows_by_code.get(code, [])
        if not observations:
            return None
        first = observations[0]
        points = [_serialize_point(row) for row in observations]
        return {
            "code": code,
            "name": first["name"],
            "unit": first["unit"],
            "frequency": first["frequency"],
            "source_api": first["source_api"],
            "latest": points[-1],
            "previous": points[-2] if len(points) > 1 else None,
            "next_release": None,
            "forecast": None,
            "points": points,
        }

    summary = []
    for metric in SUMMARY_METRICS:
        record = indicator_record(metric["code"])
        summary.append(
            {
                **metric,
                "latest": record["latest"] if record else None,
                "previous": record["previous"] if record else None,
                "points": record["points"] if record else [],
                "frequency": record["frequency"] if record else None,
                "source_api": record["source_api"] if record else None,
            }
        )

    items = [
        record
        for code in category_codes
        if (record := indicator_record(code)) is not None
    ]
    category_name = next(item["name"] for item in CATEGORIES if item["code"] == category)
    return {
        "country": {"code": "CN", "name": "中国"},
        "category": category,
        "category_name": category_name,
        "categories": list(CATEGORIES),
        "available": bool(items),
        "summary": summary,
        "items": items,
        "source_note": "数据来自本地已接入的 AKShare、国家统计局等宏观序列；预测值和下次发布时间尚未接入，缺少序列的分类显示为空。",
    }

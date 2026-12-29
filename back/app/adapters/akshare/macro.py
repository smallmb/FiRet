"""AKShare 宏观接口的请求参数、字段映射和来源值标准化。"""
from calendar import monthrange
from datetime import date
from decimal import Decimal, InvalidOperation
import re
from typing import Any

from app.adapters.akshare.business import fetch


# 国家统计局年度、季度宽表都经同一 AKShare 接口读取，具体目录和字段留在适配器。
SOURCE_REQUESTS = {
    "macro_china_nbs_gdp": {
        "api": "macro_china_nbs_nation",
        "arguments": {"kind": "年度数据", "path": "国民经济核算>国内生产总值", "period": "LAST11"},
        "source_api": "AKShare.macro_china_nbs_nation/年度数据/国民经济核算/国内生产总值",
    },
    "macro_china_nbs_quarterly_gdp": {
        "api": "macro_china_nbs_nation",
        "arguments": {
            "kind": "季度数据",
            "path": "国民经济核算>国内生产总值 (现价)",
            "period": "2015-",
        },
        "source_api": "AKShare.macro_china_nbs_nation/季度数据/国民经济核算/国内生产总值(现价)",
    },
    "macro_china_nbs_employment": {
        "api": "macro_china_nbs_nation",
        "arguments": {"kind": "年度数据", "path": "就业人员和工资>按城乡分就业人员数", "period": "LAST10"},
        "source_api": "AKShare.macro_china_nbs_nation/年度数据/就业人员和工资/按城乡分就业人员数",
    },
    "macro_china_nbs_labor": {
        "api": "macro_china_nbs_nation",
        "arguments": {"kind": "年度数据", "path": "就业人员和工资>城镇登记失业人员及失业率", "period": "LAST10"},
        "source_api": "AKShare.macro_china_nbs_nation/年度数据/就业人员和工资/城镇登记失业人员及失业率",
    },
    "macro_china_nbs_wage": {
        "api": "macro_china_nbs_nation",
        "arguments": {"kind": "年度数据", "path": "就业人员和工资>城镇非私营单位就业人员平均工资和指数", "period": "LAST10"},
        "source_api": "AKShare.macro_china_nbs_nation/年度数据/就业人员和工资/城镇非私营单位就业人员平均工资和指数",
    },
    "macro_china_nbs_budget": {
        "api": "macro_china_nbs_nation",
        "arguments": {"kind": "年度数据", "path": "财政>一般公共预算收支总额及增长速度", "period": "LAST10"},
        "source_api": "AKShare.macro_china_nbs_nation/年度数据/财政/一般公共预算收支总额及增长速度",
    },
    "macro_china_nbs_debt": {
        "api": "macro_china_nbs_nation",
        "arguments": {"kind": "年度数据", "path": "财政>中央财政债务余额情况", "period": "LAST10"},
        "source_api": "AKShare.macro_china_nbs_nation/年度数据/财政/中央财政债务余额情况",
    },
}

# 来源字段名和特殊宽表规则归 AKShare 适配器维护；业务模块只维护指标编码和口径。
SOURCE_FIELDS = {
    "macro_china_gdp": {
        "gdp": "国内生产总值-绝对值",
        "gdp_yoy": "国内生产总值-同比增长",
    },
    "macro_china_cpi": {
        "cpi_index": "全国-当月",
        "cpi_yoy": "全国-同比增长",
        "cpi_mom": "全国-环比增长",
    },
    "macro_china_ppi": {"ppi_yoy": "当月同比增长"},
    "macro_china_urban_unemployment": {"unemployment": "value"},
    "macro_china_national_tax_receipts": {
        "tax": "税收收入合计",
        "tax_yoy": "较上年同期",
    },
    "macro_china_czsr": {"gov_revenue": "当月"},
    "macro_china_lpr": {"lpr1": "LPR1Y", "lpr5": "LPR5Y"},
    "macro_china_nbs_gdp": {
        "gdp_annual": "国内生产总值(亿元)",
        "gni_annual": "国民总收入(亿元)",
        "gdp_per_capita": "人均国内生产总值(元)",
    },
    "macro_china_nbs_quarterly_gdp": {
        "manufacturing_gdp": "制造业增加值_累计值(亿元)",
        "service_gdp": "第三产业增加值_累计值(亿元)",
        "construction_gdp": "建筑业增加值_累计值(亿元)",
        "transport_gdp": "交通运输、仓储和邮政业增加值_累计值(亿元)",
        "agriculture_gdp": "农林牧渔业增加值_累计值(亿元)",
    },
    "macro_china_nbs_employment": {"employment": "就业人员(万人)"},
    "macro_china_nbs_labor": {
        "registered_unemployment": "城镇登记失业人数(万人)",
        "registered_unemployment_rate": "城镇登记失业率(%)",
    },
    "macro_china_nbs_wage": {"average_wage": "城镇非私营单位就业人员平均工资(元)"},
    "macro_china_nbs_budget": {
        "gov_budget_revenue": "一般公共预算收入(亿元)",
        "gov_budget_spending": "一般公共预算支出(亿元)",
        "gov_budget_balance": "__budget_balance__",
    },
    "macro_china_nbs_debt": {"central_debt_balance": "中央财政债务余额(亿元)"},
}

# AKShare 以亿元或万人返回的字段在适配边界转换为业务统一单位。
VALUE_DIVISORS = {
    "gdp": Decimal("10000"),
    "gov_revenue": Decimal("10000"),
    "gdp_annual": Decimal("10000"),
    "gni_annual": Decimal("10000"),
    "manufacturing_gdp": Decimal("10000"),
    "service_gdp": Decimal("10000"),
    "construction_gdp": Decimal("10000"),
    "transport_gdp": Decimal("10000"),
    "agriculture_gdp": Decimal("10000"),
    "employment": Decimal("100"),
    "registered_unemployment": Decimal("100"),
    "gov_budget_revenue": Decimal("10000"),
    "gov_budget_spending": Decimal("10000"),
    "gov_budget_balance": Decimal("10000"),
    "central_debt_balance": Decimal("10000"),
}


def fetch_macro(task: str, timeout: int = 45) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """按宏观采集任务调用 AKShare，并返回来源元数据和原始记录。"""
    request = SOURCE_REQUESTS.get(
        task, {"api": task, "arguments": {}, "source_api": task}
    )
    rows = fetch(request["api"], request["arguments"], timeout=timeout)
    return request, rows


def _decimal(value: Any) -> Decimal | None:
    """把来源值转换为有限 Decimal，过滤空值和 NaN。"""
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return number if number.is_finite() else None


def _period(label: Any, frequency: str) -> tuple[date, str] | None:
    """将 AKShare 的年月、季度和年度标签转换为统一周期。"""
    label = str(label or "").strip()
    if frequency == "year":
        match = re.fullmatch(r"(\d{4})年?", label)
        if match:
            year = int(match[1])
            return date(year, 12, 31), str(year)
        return None
    if frequency == "quarter":
        match = re.fullmatch(r"(\d{4})年(?:第)?(?:(1)-)?([1-4一二三四])季度", label)
        if match:
            quarter_numbers = {"一": 1, "二": 2, "三": 3, "四": 4}
            year, first = int(match[1]), match[2]
            quarter = quarter_numbers.get(match[3], int(match[3]) if match[3].isdigit() else 0)
            month = quarter * 3
            day = date(year, month, monthrange(year, month)[1])
            normalized = f"{year}上半年" if first and quarter == 2 else f"Q{quarter} {year}"
            return day, normalized
        match = re.fullmatch(r"(\d{4})Q([1-4])", label, re.IGNORECASE)
        if match:
            year, quarter = int(match[1]), int(match[2])
            month = quarter * 3
            return date(year, month, monthrange(year, month)[1]), f"Q{quarter} {year}"
        return None
    if frequency == "month":
        match = re.fullmatch(r"(\d{4})(?:年)?(\d{2})(?:月份|月)?", label)
        if not match:
            match = re.fullmatch(r"(\d{4})-(\d{1,2})", label)
        if match:
            year, month = int(match[1]), int(match[2])
            if 1 <= month <= 12:
                return date(year, month, monthrange(year, month)[1]), f"{year}年{month}月"
        return None
    if frequency == "release":
        try:
            day = date.fromisoformat(label[:10])
            return day, label[:10]
        except ValueError:
            return None
    return None


def _scaled(code: str, raw: Any) -> Decimal | None:
    """按 AKShare 原始单位转换成系统统一数值。"""
    value = _decimal(raw)
    divisor = VALUE_DIVISORS.get(code)
    return value / divisor if value is not None and divisor else value


def _normalize_nbs(
    task: str,
    rows: list[dict[str, Any]],
    indicators: list[tuple[str, str, str, str]],
):
    """解析国家统计局宽表，保留每个指标的年度历史观测。"""
    fields = SOURCE_FIELDS[task]
    by_indicator = {str(row.get("index") or "").strip(): row for row in rows}
    periods = {
        key for row in rows for key in row
        if key != "index" and _period(key, "year") is not None
    }
    for code, _name, _unit, frequency in indicators:
        source_field = fields[code]
        if source_field == "__budget_balance__":
            revenue = by_indicator.get("一般公共预算收入(亿元)", {})
            spending = by_indicator.get("一般公共预算支出(亿元)", {})
            for label in periods:
                parsed = _period(label, frequency)
                income = _decimal(revenue.get(label))
                expense = _decimal(spending.get(label))
                if parsed and income is not None and expense is not None:
                    day, normalized = parsed
                    yield code, day, normalized, _scaled(code, income - expense)
            continue
        source_row = by_indicator.get(source_field)
        if not source_row:
            continue
        for label, raw in source_row.items():
            if label == "index":
                continue
            parsed = _period(label, frequency)
            value = _scaled(code, raw)
            if parsed and value is not None and parsed[0] <= date.today():
                day, normalized = parsed
                yield code, day, normalized, value


def _normalize_nbs_quarterly(
    task: str,
    rows: list[dict[str, Any]],
    indicators: list[tuple[str, str, str, str]],
):
    """将国家统计局季度宽表按季度日期展开为累计增加值序列。"""
    fields = SOURCE_FIELDS[task]
    by_indicator = {str(row.get("index") or "").strip(): row for row in rows}
    periods = sorted(
        {
            label
            for row in rows
            for label in row
            if label != "index" and _period(label, "quarter") is not None
        },
        key=lambda label: _period(label, "quarter")[0],
    )
    for code, _name, _unit, frequency in indicators:
        source_row = by_indicator.get(fields[code])
        if not source_row:
            continue
        for label in periods:
            parsed = _period(label, frequency)
            value = _scaled(code, source_row.get(label))
            if parsed and value is not None and parsed[0] <= date.today():
                day, normalized = parsed
                yield code, day, normalized, value


def normalize_macro(
    task: str,
    rows: list[dict[str, Any]],
    indicators: list[tuple[str, str, str, str]],
):
    """将 AKShare 原始记录映射为系统统一的指标、周期和数值。"""
    if task == "macro_china_nbs_quarterly_gdp":
        yield from _normalize_nbs_quarterly(task, rows, indicators)
        return
    if task in SOURCE_REQUESTS:
        yield from _normalize_nbs(task, rows, indicators)
        return

    fields = SOURCE_FIELDS[task]
    for code, _name, _unit, frequency in indicators:
        source_field = fields[code]
        for row in rows:
            if code == "unemployment" and str(row.get("item", "")).strip() != "全国城镇调查失业率":
                continue
            label = str(
                row.get("季度") or row.get("月份") or row.get("date")
                or row.get("TRADE_DATE") or ""
            )
            parsed = _period(label, frequency)
            value = _scaled(code, row.get(source_field))
            if parsed and value is not None and parsed[0] <= date.today():
                day, normalized = parsed
                yield code, day, normalized, value

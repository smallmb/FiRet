"""按行情业务读取中国股票筛选表；外部采集仍由行情和基本面适配器负责。"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from math import sqrt
from statistics import pstdev
from time import monotonic
from typing import Any

from sqlalchemy import Date as SQLDate
from sqlalchemy import DateTime, Numeric, String, and_, case, cast, func, lateral, literal, or_, select, true, type_coerce
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import aliased

from app.platform.database import get_session_factory
from app.modules.fundamentals.dividend_model import DividendEvent
from app.modules.fundamentals.models import (
    DailyValuation,
    FinancialMetricValue,
    FinancialReport,
)
from app.modules.fundamentals.extensions import CompanyProfile
from app.modules.instruments.exchange_models import AStockDimension, HKStockDimension
from app.modules.instruments.instrument_model import InstrumentDimension
from app.modules.quotes.models import (
    AStockDailyBar,
    AStockQuote,
    HKIndexDailyBar,
    HKStockDailyBar,
    HKStockQuote,
    MainlandIndexDailyBar,
)
from app.modules.technical.models import TechnicalIndicator, TechnicalRating
from app.modules.quotes.published_market import published_market


# 列定义与 TradingView 页面逐项核对；值只映射到本地可验证的数据口径。
CATEGORY_FIELDS: dict[str, list[tuple[str, str]]] = {
    "overview": [
        ("TickerUniversal", "商品代码"), ("Price", "价格"), ("Change|TimeResolution1D", "涨跌 %"),
        ("Volume|TimeResolution1D", "成交量"), ("RelativeVolume|TimeResolution1D", "相对成交量"),
        ("MarketCap", "总市值"), ("PriceToEarnings", "P/E"), ("EpsDiluted|ttm", "摊薄每股收益 净利率，TTM"),
        ("EpsDilutedGrowth|YoYTTM", "每股收益缓慢增长 TTM同比"), ("DividendsYield|ttm", "股息收益率 % 净利率，TTM"),
        ("Sector", "板块"), ("AnalystRating", "分析师评级"),
    ],
    "performance": [
        ("TickerUniversal", "商品代码"), ("Price", "价格"), ("Change|TimeResolution1D", "涨跌 %"),
        ("Performance|Interval1W", "表现 % 1周"), ("Performance|Interval1M", "表现 % 1月"),
        ("Performance|Interval3M", "表现 % 3月"), ("Performance|Interval6M", "表现 % 6月"),
        ("Performance|IntervalYTD", "表现 % YTD"), ("Performance|Interval1Y", "表现 % 1年"),
        ("Performance|Interval5Y", "表现 % 5年"), ("Performance|Interval10Y", "表现 % 10年"),
        ("Performance|IntervalAll", "表现 % 全部时间"), ("Volatility|Interval1W", "波动率 1周"),
        ("Volatility|Interval1M", "波动率 1月"),
    ],
    "technicals": [
        ("TickerUniversal", "商品代码"), ("TechnicalRating|TimeResolution1D", "技术评级"),
        ("RatingMa|TimeResolution1D", "MA评级"), ("RatingOscillators|TimeResolution1D", "Os评级"),
        ("RelativeStrengthIndex|14|TimeResolution1D", "RSI,14"), ("Momentum|10|TimeResolution1D", "Mom,10"),
        ("AwesomeOscillator|TimeResolution1D", "AO动量震荡指标"),
        ("CommodityChannelIndex|20|TimeResolution1D", "CCI,20"),
        ("Stochastic|14,3,3|TimeResolution1D|Stochastic:K", "Stoch,14,3,3 %K"),
        ("Stochastic|14,3,3|TimeResolution1D|Stochastic:D", "Stoch,14,3,3 %D"),
        ("Macd|12,26|TimeResolution1D|Macd:Level", "MACD,12,26 Level"),
        ("Macd|12,26|TimeResolution1D|Macd:Signal", "MACD,12,26 Signal"),
    ],
    "valuation": [
        ("TickerUniversal", "商品代码"), ("MarketCap", "总市值"), ("MarketCapPerf|Interval1Y", "市值表现 % 1年"),
        ("PriceToEarnings", "P/E"), ("PriceToEarningsToGrowth|ttm", "PEG 净利率，TTM"),
        ("PriceToSales", "市销率"), ("PriceToBook", "P/B"), ("PriceToCashFlow", "P/CF"),
        ("PriceToFreeCashFlow", "P/FCF"), ("PriceToCashRatio", "价格/现金"), ("Ev", "企业价值"),
        ("EvToRevenue|ttm", "EV/收入 净利率，TTM"), ("EvToEbit|ttm", "EV/EBIT 净利率，TTM"),
        ("EvToEbitda|ttm", "EV/EBITDA 净利率，TTM"),
    ],
    "dividends": [
        ("TickerUniversal", "商品代码"), ("DividendsPerShare|fy", "每股股息 FY"),
        ("DividendsPerShare|fq", "每股股息 FQ"), ("DividendsYield|ttm", "股息收益率 % 净利率，TTM"),
        ("DividendsYieldForward", "股息收益率%（指示）"), ("DividendPayoutRatio|ttm", "派息率 % 净利率，TTM"),
        ("DividendsPerShareGrowth|YoYAnnual", "DPS增长 % 年度同比"),
        ("ContinuousDivPayout", "持续股息支付"), ("ContinuousDivGrowth", "持续股息增长"),
    ],
    "profitability": [
        ("TickerUniversal", "商品代码"), ("GrossMargin|ttm", "毛利率 净利率，TTM"),
        ("OperatingMargin|ttm", "Op保证金 % 净利率，TTM"), ("PreTaxMargin|ttm", "税前利润率 净利率，TTM"),
        ("NetMargin|ttm", "净利率 % 净利率，TTM"), ("FreeCashFlowMargin|ttm", "自由现金流保证金 净利率，TTM"),
        ("ReturnOnAssets|ttm", "资产收益率 净利率，TTM"), ("ReturnOnEquity|ttm", "净资产收益率 净利率，TTM"),
        ("ReturnOnInvestedCapital|ttm", "ROIC 净利率，TTM"), ("ResearchNDevelopmentRatio|ttm", "研发比率 净利率，TTM"),
        ("SellingGeneralNAdminExpensesRatio|ttm", "SG&A比率 净利率，TTM"),
    ],
    "incomeStatement": [
        ("TickerUniversal", "商品代码"), ("RecentFiscalPeriod|current", "财务期间 目前"),
        ("FiscalPeriodEndDate|current", "财务期末 目前"), ("TotalRevenue|ttm", "收入 净利率，TTM"),
        ("RevenueGrowth|YoYTTM", "收入增长 TTM同比"), ("GrossProfit|ttm", "毛利润 净利率，TTM"),
        ("OperatingIncome|ttm", "营业收入 净利率，TTM"), ("NetIncome|ttm", "净收入 净利率，TTM"),
        ("Ebitda|ttm", "税息折旧及摊销前利润(EBITDA) 净利率，TTM"),
        ("EpsDiluted|ttm", "摊薄每股收益 净利率，TTM"),
        ("EpsDilutedGrowth|YoYTTM", "每股收益缓慢增长 TTM同比"),
    ],
    "balanceSheet": [
        ("TickerUniversal", "商品代码"), ("RecentFiscalPeriod|current", "财务期间 目前"),
        ("FiscalPeriodEndDate|current", "财务期末 目前"), ("TotalAssets|fq", "总资产 FQ"),
        ("TotalCurrentAssets|fq", "流动资产 FQ"), ("CashNShortTermInvest|fq", "手头现金 FQ"),
        ("TotalLiabilities|fq", "总负债 FQ"), ("TotalDebt|fq", "总债务 FQ"), ("NetDebt|fq", "净债务 FQ"),
        ("TotalEquity|fq", "权益总额 FQ"), ("CurrentRatio|fq", "流动比率 FQ"),
        ("QuickRatio|fq", "速动比率 FQ"), ("DebtToEquityRatio|fq", "债务/股权 FQ"),
        ("CashToDebt|fq", "现金/债务 FQ"),
    ],
    "cashFlow": [
        ("TickerUniversal", "商品代码"), ("RecentFiscalPeriod|current", "财务期间 目前"),
        ("FiscalPeriodEndDate|current", "财务期末 目前"), ("CashFromOperating|ttm", "经营CF 净利率，TTM"),
        ("CashFromInvesting|ttm", "投资CF 净利率，TTM"), ("CashFromFinancing|ttm", "融资CF 净利率，TTM"),
        ("FreeCashFlow|ttm", "FCF 净利率，TTM"), ("CapitalExpenditures|ttm", "CapEx 净利率，TTM"),
    ],
}


# 将本地标准财务指标映射到页面中的字段代码；无等价口径时不做推测。
FINANCIAL_FIELD_CODES: dict[str, str] = {
    "TotalRevenue|ttm": "revenue",
    "GrossProfit|ttm": "gross_profit",
    "OperatingIncome|ttm": "operating_income",
    "NetIncome|ttm": "net_profit",
    "EpsDiluted|ttm": "eps_diluted",
    "TotalAssets|fq": "total_assets",
    "TotalLiabilities|fq": "total_liabilities",
    "TotalEquity|fq": "total_equity",
    "CurrentRatio|fq": "current_ratio",
    "QuickRatio|fq": "quick_ratio",
    "CashFromOperating|ttm": "operating_cash_flow",
}


FINANCIAL_SORT_FIELDS = {
    "TotalAssets|fq": "total_assets",
}
FLOW_METRICS = {
    "revenue", "gross_profit", "cost_of_revenue", "operating_income", "net_profit",
    "net_profit_parent", "eps_diluted", "eps_basic", "operating_cash_flow",
}
TECHNICAL_CODES = {
    "RelativeStrengthIndex|14|TimeResolution1D": "RSI14",
    "Momentum|10|TimeResolution1D": "MOM10",
    "AwesomeOscillator|TimeResolution1D": "AO",
    "CommodityChannelIndex|20|TimeResolution1D": "CCI20",
    "Stochastic|14,3,3|TimeResolution1D|Stochastic:K": "STOCH_K14",
    "Macd|12,26|TimeResolution1D|Macd:Level": "MACD_HIST",
}
PERFORMANCE_DAYS = {
    "Performance|Interval1W": 7,
    "Performance|Interval1M": 30,
    "Performance|Interval3M": 91,
    "Performance|Interval6M": 182,
    "Performance|Interval1Y": 365,
    "Performance|Interval5Y": 365 * 5,
    "Performance|Interval10Y": 365 * 10,
}
RANKS = {
    "all-stocks", "gainers", "losers", "large-cap", "small-cap", "largest-employers",
    "high-dividend", "highest-net-income", "highest-cash", "highest-profit-per-employee",
    "highest-revenue-per-employee", "active", "volume", "unusual-volume", "most-volatile", "high-beta",
    "best-performing", "highest-revenue", "most-expensive", "penny-stocks", "overbought",
    "oversold", "ath", "atl", "52wk-high", "52wk-low",
}
SUPPORTED_RANKS = RANKS - {"highest-cash"}
FINANCIAL_RANKS = {
    "largest-employers", "highest-net-income", "highest-revenue",
    "highest-profit-per-employee", "highest-revenue-per-employee",
}
RANK_METHODOLOGIES = {
    "all-stocks": "按股票代码升序。",
    "gainers": "按已发布行情截面中大于 0 的涨幅降序。",
    "losers": "按已发布行情截面中小于 0 的涨幅升序。",
    "large-cap": "按最新估值记录中的总市值降序。",
    "small-cap": "按最新估值记录中的总市值升序。",
    "largest-employers": "按公司资料中的员工人数降序；当前 A 股员工人数尚未接入。",
    "high-dividend": "按最新估值记录中的股息率降序。",
    "highest-net-income": "按财报 TTM 净利润降序。",
    "highest-cash": "需要货币资金或现金及现金等价物字段；当前未采集。",
    "highest-profit-per-employee": "按财报 TTM 净利润除以公司员工人数降序。",
    "highest-revenue-per-employee": "按财报 TTM 营业收入除以公司员工人数降序。",
    "active": "按已发布行情截面的成交额降序。",
    "volume": "按已发布行情截面的成交股数降序。",
    "unusual-volume": "按已发布成交量与此前 45 个自然日内最近 10 根未复权日线均量的比值降序。",
    "most-volatile": "按已发布行情截面的日内振幅降序，计算方式为（最高价－最低价）/最低价。",
    "high-beta": "按约 60 个交易日日收益率相对上证综指的贝塔值降序。",
    "best-performing": "按最新报价相对一年前附近日线收盘价的涨幅降序；使用未复权日线。",
    "highest-revenue": "按财报 TTM 营业收入降序。",
    "most-expensive": "按最新报价价格降序。",
    "penny-stocks": "按最新报价价格升序。",
    "overbought": "筛选 RSI(14) 大于等于 70 的股票，按 RSI 降序。",
    "oversold": "筛选 RSI(14) 小于等于 30 的股票，按 RSI 升序。",
    "ath": "筛选最新报价达到或超过报价日之前历史日线最高价的股票。",
    "atl": "筛选最新报价达到或低于报价日之前历史日线最低价的股票。",
    "52wk-high": "筛选最新报价达到或超过过去 365 个自然日日线最高价的股票。",
    "52wk-low": "筛选最新报价达到或低于过去 365 个自然日日线最低价的股票。",
}
RANK_DISPLAY_FIELDS = {
    "largest-employers": ("EmployeeCount", "员工人数", 1.0),
    "highest-net-income": ("NetIncome|ttm", "净利润 TTM", 1.0),
    "highest-profit-per-employee": ("NetProfitPerEmployee|ttm", "人均净利润 TTM", 1.0),
    "highest-revenue-per-employee": ("RevenuePerEmployee|ttm", "人均收入 TTM", 1.0),
    "highest-revenue": ("TotalRevenue|ttm", "收入 TTM", 1.0),
    "most-volatile": ("IntradayRangePercent", "日内振幅 %", 100.0),
    "high-beta": ("Beta|Interval60D", "贝塔（60交易日）", 1.0),
    "best-performing": ("Performance|Interval1Y", "表现 % 1年", 1.0),
    "ath": ("PriceToAllTimeHigh", "相对历史高点 %", 100.0),
    "atl": ("PriceToAllTimeLow", "相对历史低点 %", 100.0),
    "52wk-high": ("PriceTo52WeekHigh", "相对52周高点 %", 100.0),
    "52wk-low": ("PriceTo52WeekLow", "相对52周低点 %", 100.0),
    "overbought": ("RelativeStrengthIndex|14|TimeResolution1D", "RSI,14", 1.0),
    "oversold": ("RelativeStrengthIndex|14|TimeResolution1D", "RSI,14", 1.0),
}
_RANK_SCORE_CACHE_TTL_SECONDS = 300
_RANK_SCORE_CACHE: dict[tuple[str, str, str], tuple[float, list[int], dict[int, float]]] = {}


def _normalize_screener_market(market: str | None) -> str:
    """规范化筛选器市场代码，仅允许中国大陆与香港。"""
    token = (market or "CN").strip().upper()
    if token in {"", "CN"}:
        return "CN"
    if token in {"HK", "HKEX"}:
        return "HKEX"
    raise ValueError("不支持的市场代码，仅支持 CN 或 HKEX")


def _market_tables(market: str) -> tuple[Any, Any, Any, Any, str]:
    """返回对应市场的维度表、最新报价表、个股日线表、基准指数日线表和基准代码。"""
    if market == "HKEX":
        return HKStockDimension, HKStockQuote, HKStockDailyBar, HKIndexDailyBar, "HKEX:HSI"
    return AStockDimension, AStockQuote, AStockDailyBar, MainlandIndexDailyBar, "SSE:000001"


def _published_quote_model(quote_table: Any, rows: list[dict[str, Any]]) -> Any:
    """将已发布截面作为只读关系参与筛选，避免回读未同步的最新报价表。"""
    fields = ("price", "change_percent", "volume", "turnover", "high", "low", "volume_unit",
              "as_of", "provider", "source_api", "fetched_at")
    payload = {}
    for row in rows:
        values = {field: row.get(field) for field in fields}
        if isinstance(values["fetched_at"], datetime):
            values["fetched_at"] = values["fetched_at"].isoformat()
        payload[row["symbol"]] = values
    pairs = func.jsonb_each(literal(payload, type_=JSONB)).table_valued("key", "value")
    value = type_coerce(pairs.c.value, JSONB)
    columns = [pairs.c.key.label("symbol")]
    for field in fields:
        column_type = (Numeric if field in {"price", "change_percent", "volume", "turnover", "high", "low"}
                       else DateTime(timezone=True) if field == "fetched_at" else String)
        columns.append(cast(value[field].astext, column_type).label(field))
    published = select(*columns).cte("published_quotes").prefix_with("MATERIALIZED", dialect="postgresql")
    return aliased(quote_table, alias=published, adapt_on_names=True)


def _number(value: Any) -> float | None:
    """把数据库数值转为 JSON 可序列化数字。"""
    return float(value) if value is not None else None


def _quote_trade_date_expression(quote_model: Any = AStockQuote):
    """从来源行情时间提取交易日，确保历史指标与最新报价使用同一时点。"""
    return func.substr(quote_model.as_of, 1, 10).cast(SQLDate)


def _quote_trade_date(value: Any) -> date | None:
    """解析报价来源时间中的交易日期。"""
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


def _ttm_value(series: dict[date, tuple[str, float]], period: date) -> float | None:
    """根据累计季报和上年同期差额计算真实 TTM 流量值。"""
    current = series.get(period)
    if current is None:
        return None
    report_type, current_value = current
    if report_type in {"annual_ytd", "annual"}:
        return current_value
    if report_type not in {"quarter1_ytd", "quarter_ytd", "quarter3_ytd", "interim_ytd"}:
        return None
    last_year = [
        (report_date, item)
        for report_date, item in series.items()
        if report_date.year == period.year - 1 and report_date.month == 12 and item[0] in {"annual_ytd", "annual"}
    ]
    prior_same_period = [
        (report_date, item)
        for report_date, item in series.items()
        if report_date.year == period.year - 1
        and report_date.month == period.month
        and item[0] in {"quarter1_ytd", "quarter_ytd", "quarter3_ytd", "interim_ytd"}
    ]
    if not last_year or not prior_same_period:
        return None
    previous_annual = max(last_year, key=lambda pair: pair[0])[1][1]
    previous_ytd = max(prior_same_period, key=lambda pair: pair[0])[1][1]
    return current_value + previous_annual - previous_ytd


def _financial_history(
    session: Any,
    instrument_ids: list[int],
    metric_codes: set[str],
) -> tuple[dict[int, dict[str, float]], dict[int, date]]:
    """批量读取当前页财报，计算有足够同期报告支撑的 TTM 指标。"""
    if not instrument_ids or not metric_codes:
        return {}, {}
    records = session.execute(
        select(
            FinancialReport.instrument_id,
            FinancialReport.report_period,
            FinancialReport.report_type,
            FinancialMetricValue.metric_code,
            FinancialMetricValue.metric_value,
            FinancialReport.report_id,
        )
        .join(FinancialMetricValue, FinancialMetricValue.report_id == FinancialReport.report_id)
        .where(
            FinancialReport.instrument_id.in_(instrument_ids),
            FinancialReport.report_period >= date.today() - timedelta(days=365 * 3),
            FinancialMetricValue.metric_code.in_(metric_codes),
            FinancialMetricValue.segment_code == "consolidated",
        )
        .order_by(FinancialReport.report_period.desc(), FinancialReport.report_id.desc())
    ).all()
    histories: dict[int, dict[str, dict[date, tuple[str, float]]]] = defaultdict(lambda: defaultdict(dict))
    latest_period: dict[int, date] = {}
    # 同一报告期有多个采集来源时，只采用最新报告记录，避免重复叠加。
    for instrument_id, report_period, report_type, metric_code, metric_value, _report_id in records:
        latest_period[instrument_id] = max(latest_period.get(instrument_id, report_period), report_period)
        histories[instrument_id][metric_code].setdefault(
            report_period,
            (report_type, float(metric_value)),
        )
    output: dict[int, dict[str, float]] = defaultdict(dict)
    for instrument_id, codes in histories.items():
        for code, series in codes.items():
            if not series:
                continue
            report_date = max(series)
            raw = series.get(report_date)
            if raw is not None:
                # FQ 字段使用最新报告期原值；TTM 字段只在可验证四季口径后提供。
                output[instrument_id][code] = raw[1]
            if code in FLOW_METRICS:
                ttm = _ttm_value(series, report_date)
                if ttm is not None:
                    output[instrument_id][f"{code}__ttm"] = ttm
                previous_periods = [
                    item_date for item_date in series
                    if item_date.year == report_date.year - 1 and item_date.month == report_date.month
                ]
                if previous_periods:
                    prior_ttm = _ttm_value(series, max(previous_periods))
                    if prior_ttm is not None:
                        output[instrument_id][f"{code}__prior_ttm"] = prior_ttm
    return output, latest_period


def _financial_rank_scores(
    session: Any,
    rank: str,
    search: str | None,
    dim_model: Any = AStockDimension,
) -> tuple[list[int], dict[int, float]]:
    """在完整候选证券集合上计算财务和雇员榜单，避免只给当前页排序。"""
    candidates = select(
        dim_model.code,
        InstrumentDimension.instrument_id,
    ).join(
        InstrumentDimension,
        and_(InstrumentDimension.symbol == dim_model.symbol, InstrumentDimension.instrument_type == "stock"),
    ).where(dim_model.is_active.is_(True))
    if search and search.strip():
        needle = f"%{search.strip()}%"
        candidates = candidates.where(or_(dim_model.code.ilike(needle), dim_model.name.ilike(needle)))
    candidate_rows = session.execute(candidates).all()
    instrument_ids = [instrument_id for _code, instrument_id in candidate_rows]
    if not instrument_ids:
        return [], {}

    if rank == "largest-employers":
        employee_rows = session.execute(
            select(CompanyProfile.instrument_id, CompanyProfile.employee_count)
            .where(
                CompanyProfile.instrument_id.in_(instrument_ids),
                CompanyProfile.employee_count.is_not(None),
                CompanyProfile.employee_count > 0,
            )
        ).all()
        scores = {instrument_id: float(employee_count) for instrument_id, employee_count in employee_rows}
    else:
        metric_code = "net_profit" if rank in {"highest-net-income", "highest-profit-per-employee"} else "revenue"
        financial, _latest_report_dates = _financial_history(session, instrument_ids, {metric_code})
        scores = {}
        employees: dict[int, int] = {}
        if rank in {"highest-profit-per-employee", "highest-revenue-per-employee"}:
            employee_rows = session.execute(
                select(CompanyProfile.instrument_id, CompanyProfile.employee_count)
                .where(
                    CompanyProfile.instrument_id.in_(instrument_ids),
                    CompanyProfile.employee_count.is_not(None),
                    CompanyProfile.employee_count > 0,
                )
            ).all()
            employees = {instrument_id: employee_count for instrument_id, employee_count in employee_rows}
        for instrument_id, values in financial.items():
            ttm_value = values.get(f"{metric_code}__ttm")
            if ttm_value is None:
                continue
            employee_count = employees.get(instrument_id)
            if rank.endswith("per-employee"):
                if not employee_count:
                    continue
                ttm_value /= employee_count
            scores[instrument_id] = ttm_value

    code_by_id = {instrument_id: code for code, instrument_id in candidate_rows}
    ordered_ids = sorted(scores, key=lambda instrument_id: (-scores[instrument_id], code_by_id.get(instrument_id, "")))
    return ordered_ids, scores


def _rank_cache_key(market: str, rank: str, search: str | None) -> tuple[str, str, str]:
    """按市场、榜单和搜索词区分短期排序快照。"""
    return market, rank, (search or "").strip().casefold()


def _get_rank_score_cache(market: str, rank: str, search: str | None) -> tuple[list[int], dict[int, float]] | None:
    """返回五分钟内的排序结果，避免翻页或重复点选时重算全市场指标。"""
    key = _rank_cache_key(market, rank, search)
    entry = _RANK_SCORE_CACHE.get(key)
    if entry is None:
        return None
    expires_at, instrument_ids, scores = entry
    if expires_at <= monotonic():
        _RANK_SCORE_CACHE.pop(key, None)
        return None
    return instrument_ids, scores


def _set_rank_score_cache(
    market: str,
    rank: str,
    search: str | None,
    instrument_ids: list[int],
    scores: dict[int, float],
) -> None:
    """保存轻量排序快照，并清除已过期的搜索结果。"""
    now = monotonic()
    expired = [key for key, entry in _RANK_SCORE_CACHE.items() if entry[0] <= now]
    for key in expired:
        _RANK_SCORE_CACHE.pop(key, None)
    _RANK_SCORE_CACHE[_rank_cache_key(market, rank, search)] = (
        now + _RANK_SCORE_CACHE_TTL_SECONDS,
        instrument_ids,
        scores,
    )


def _relative_volume_expression(dim_model: Any = AStockDimension, quote_model: Any = AStockQuote, bar_model: Any = AStockDailyBar):
    """读取报价日前最近十根日线的成交量均值，样本不足时留空。"""
    quote_day = _quote_trade_date_expression(quote_model)
    recent = (
        select(bar_model.volume)
        .where(
            bar_model.symbol == dim_model.symbol,
            bar_model.adjust_mode == "none",
            bar_model.volume.is_not(None),
            bar_model.trade_date < quote_day,
            bar_model.trade_date >= quote_day - timedelta(days=45),
        )
        .order_by(bar_model.trade_date.desc()).limit(10)
        .correlate(dim_model, quote_model)
        .subquery()
    )
    return select(case((func.count() == 10, func.avg(recent.c.volume)))).scalar_subquery()


def _performance_reference_lateral(dim_model: Any = AStockDimension, quote_model: Any = AStockQuote, bar_model: Any = AStockDailyBar):
    """按每只股票的索引读取一年前基准日附近最近的收盘价。"""
    quote_day = _quote_trade_date_expression(quote_model)
    cutoff = quote_day - timedelta(days=365)
    return lateral(
        select(bar_model.close.label("close"))
        .where(
            bar_model.symbol == dim_model.symbol,
            bar_model.adjust_mode == "none",
            bar_model.trade_date <= cutoff,
            bar_model.trade_date >= cutoff - timedelta(days=45),
        )
        .order_by(bar_model.trade_date.desc())
        .limit(1)
        .correlate(dim_model, quote_model)
    ).alias("stock_one_year_reference_close")


def _historical_extremes_lateral(
    days_back: int | None,
    dim_model: Any = AStockDimension,
    quote_model: Any = AStockQuote,
    bar_model: Any = AStockDailyBar,
):
    """按每只股票的索引聚合最高价和最低价，避免对千万行日线全表分组。"""
    quote_day = _quote_trade_date_expression(quote_model)
    statement = select(
        func.max(bar_model.high).label("period_high"),
        func.min(bar_model.low).label("period_low"),
    ).where(
        bar_model.symbol == dim_model.symbol,
        bar_model.adjust_mode == "none",
        bar_model.trade_date <= quote_day,
    )
    if days_back is not None:
        statement = statement.where(bar_model.trade_date >= quote_day - timedelta(days=days_back))
    return lateral(statement.correlate(dim_model, quote_model)).alias("stock_historical_extremes")


def _beta_expression(
    dim_model: Any = AStockDimension,
    quote_model: Any = AStockQuote,
    bar_model: Any = AStockDailyBar,
    index_bar_model: Any = MainlandIndexDailyBar,
    benchmark_symbol: str = "SSE:000001",
):
    """按每只股票索引读取约 60 个交易日，与对应市场基准指数计算短期贝塔。"""
    quote_day = _quote_trade_date_expression(quote_model)
    cutoff = quote_day - timedelta(days=120)
    stock_previous = func.lag(bar_model.close).over(order_by=bar_model.trade_date)
    stock_bars = (
        select(
            bar_model.trade_date.label("trade_date"),
            bar_model.close.label("close"),
            stock_previous.label("previous_close"),
        )
        .where(
            bar_model.symbol == dim_model.symbol,
            bar_model.adjust_mode == "none",
            bar_model.trade_date <= quote_day,
            bar_model.trade_date >= cutoff,
        )
        .order_by(bar_model.trade_date.desc())
        .limit(60)
        .correlate(dim_model, quote_model)
        .subquery("stock_beta_bars")
    )
    market_previous = func.lag(index_bar_model.close).over(order_by=index_bar_model.trade_date)
    market_bars = (
        select(
            index_bar_model.trade_date.label("trade_date"),
            index_bar_model.close.label("close"),
            market_previous.label("previous_close"),
        )
        .where(
            index_bar_model.symbol == benchmark_symbol,
            index_bar_model.trade_date <= quote_day,
            index_bar_model.trade_date >= cutoff,
        )
        .correlate(dim_model, quote_model)
        .subquery("benchmark_beta_bars")
    )
    stock_return = stock_bars.c.close / func.nullif(stock_bars.c.previous_close, 0) - 1
    market_return = market_bars.c.close / func.nullif(market_bars.c.previous_close, 0) - 1
    return (
        select(func.covar_pop(stock_return, market_return) / func.nullif(func.var_pop(market_return), 0))
        .select_from(stock_bars.join(market_bars, market_bars.c.trade_date == stock_bars.c.trade_date))
        .where(stock_bars.c.previous_close.is_not(None), market_bars.c.previous_close.is_not(None))
        .having(func.count() >= 40)
        .correlate(dim_model, quote_model)
        .scalar_subquery()
    )


def _unavailable_rank_response(rank: str, category: str, page: int, page_size: int, notice: str) -> dict[str, Any]:
    """对缺少必要字段的榜单返回明确状态，不把空数据伪装成正常榜单。"""
    return {
        "data": {
            "items": [],
            "columns": _rank_columns(category, rank),
            "category": category,
            "rank": rank,
            "rank_available": False,
            "rank_notice": notice,
            "rank_methodology": RANK_METHODOLOGIES.get(rank),
            "total": 0,
            "page": page,
            "page_size": page_size,
            "has_more": False,
            "coverage": {"quote_count": 0, "valuation_count": 0, "financial_count": 0},
            "provenance": [],
        },
        "status": "unavailable",
        "source": "backend",
        "as_of": None,
        "updated_at": None,
        "data_mode": "unavailable",
        "provider": "本地数据库",
        "source_api": "postgresql",
        "fetched_at": None,
        "warning": notice,
    }


def _rank_columns(category: str, rank: str) -> list[dict[str, str]]:
    """为榜单增加其实际排序指标列，避免只排序却不展示排序依据。"""
    fields = list(CATEGORY_FIELDS[category])
    display = RANK_DISPLAY_FIELDS.get(rank)
    if display and display[0] not in {field for field, _label in fields}:
        fields.insert(1, (display[0], display[1]))
    return [{"field": field, "label": label} for field, label in fields]


def _daily_history(
    session: Any,
    symbols: list[str],
    category: str,
    quote_dates: dict[str, date],
    bar_model: Any = AStockDailyBar,
) -> dict[str, list[tuple[date, float]]]:
    """按当前页和当前标签读取历史收盘价，避免一次加载全市场历史 K 线。"""
    if not symbols or category not in {"overview", "performance", "valuation"}:
        return {}
    earliest = date.today() - timedelta(days=365 * 10 + 20) if category != "overview" else date.today() - timedelta(days=45)
    rows = session.execute(
        select(bar_model.symbol, bar_model.trade_date, bar_model.close)
        .where(
            bar_model.symbol.in_(symbols),
            bar_model.adjust_mode == "none",
            bar_model.trade_date >= earliest,
        )
        .order_by(bar_model.symbol, bar_model.trade_date)
    ).all()
    history: dict[str, list[tuple[date, float]]] = defaultdict(list)
    for symbol, trade_date, close in rows:
        quote_date = quote_dates.get(symbol)
        if quote_date is not None and trade_date > quote_date:
            continue
        history[symbol].append((trade_date, float(close)))
    return history


def _period_close(history: list[tuple[date, float]], cutoff: date) -> float | None:
    """返回目标日期及之前最近一个有交易的收盘价。"""
    for trade_date, close in reversed(history):
        if trade_date <= cutoff:
            return close
    return None


def _performance_values(history: list[tuple[date, float]], price: float | None) -> dict[str, float | None]:
    """由本地日 K 计算页面区间收益与年化波动率，不请求外部行情接口。"""
    if not history or price is None:
        return {}
    latest_date = history[-1][0]
    result: dict[str, float | None] = {}
    for field, days in PERFORMANCE_DAYS.items():
        reference = _period_close(history, latest_date - timedelta(days=days))
        result[field] = (price / reference - 1) * 100 if reference else None
    result["Performance|IntervalYTD"] = (
        (price / _period_close(history, date(latest_date.year - 1, 12, 31)) - 1) * 100
        if _period_close(history, date(latest_date.year - 1, 12, 31)) else None
    )
    result["Performance|IntervalAll"] = (price / history[0][1] - 1) * 100 if history[0][1] else None
    for field, sessions in (("Volatility|Interval1W", 5), ("Volatility|Interval1M", 21)):
        closes = [close for _, close in history[-(sessions + 1):]]
        returns = [right / left - 1 for left, right in zip(closes, closes[1:]) if left]
        result[field] = pstdev(returns) * sqrt(252) * 100 if len(returns) >= 2 else None
    return result


def _technical_values(session: Any, instrument_ids: list[int], quote_model: Any = AStockQuote) -> tuple[dict[int, dict[str, float]], dict[int, dict[str, Any]]]:
    """批量读取当前页已保存的日线指标与综合评级。"""
    if not instrument_ids:
        return {}, {}
    indicators = session.execute(
        select(TechnicalIndicator.instrument_id, TechnicalIndicator.indicator_code, TechnicalIndicator.value, TechnicalIndicator.as_of)
        .where(
            TechnicalIndicator.instrument_id.in_(instrument_ids),
            TechnicalIndicator.as_of <= func.substr(quote_model.as_of, 1, 10).cast(SQLDate),
            TechnicalIndicator.interval == "1D",
            TechnicalIndicator.adjust_mode == "none",
            TechnicalIndicator.as_of >= date.today() - timedelta(days=45),
        )
        .join(InstrumentDimension, InstrumentDimension.instrument_id == TechnicalIndicator.instrument_id)
        .join(quote_model, quote_model.symbol == InstrumentDimension.symbol)
        .order_by(TechnicalIndicator.as_of.desc())
    ).all()
    values: dict[int, dict[str, float]] = defaultdict(dict)
    indicator_date: dict[int, date] = {}
    for instrument_id, indicator_code, value, as_of in indicators:
        indicator_date.setdefault(instrument_id, as_of)
        if as_of == indicator_date[instrument_id]:
            values[instrument_id][indicator_code] = float(value)
    ratings = session.execute(
        select(TechnicalRating)
        .where(
            TechnicalRating.instrument_id.in_(instrument_ids),
            TechnicalRating.as_of <= func.substr(quote_model.as_of, 1, 10).cast(SQLDate),
            TechnicalRating.interval == "1D",
            TechnicalRating.adjust_mode == "none",
            TechnicalRating.as_of >= date.today() - timedelta(days=45),
        )
        .join(InstrumentDimension, InstrumentDimension.instrument_id == TechnicalRating.instrument_id)
        .join(quote_model, quote_model.symbol == InstrumentDimension.symbol)
        .order_by(TechnicalRating.as_of.desc())
    ).scalars().all()
    latest_ratings: dict[int, Any] = {}
    for rating in ratings:
        latest_ratings.setdefault(rating.instrument_id, rating)
    return values, latest_ratings


def _dividend_values(session: Any, instrument_ids: list[int], prices: dict[int, float | None]) -> dict[int, dict[str, float]]:
    """根据已采集的除息日现金派息记录计算每股派息和可验证的股息率。"""
    if not instrument_ids:
        return {}
    events = session.execute(
        select(
            DividendEvent.instrument_id,
            DividendEvent.ex_date,
            DividendEvent.cash_dividend_per_share,
        )
        .where(
            DividendEvent.instrument_id.in_(instrument_ids),
            DividendEvent.ex_date.is_not(None),
            DividendEvent.cash_dividend_per_share.is_not(None),
            DividendEvent.ex_date >= date.today() - timedelta(days=730),
        )
        .order_by(DividendEvent.ex_date.desc())
    ).all()
    today = date.today()
    output: dict[int, dict[str, float]] = defaultdict(dict)
    yearly: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    for instrument_id, ex_date, amount in events:
        per_share = float(amount)
        yearly[instrument_id][ex_date.year] += per_share
        if today - timedelta(days=365) < ex_date <= today:
            output[instrument_id]["DividendsPerShare|ttm"] = output[instrument_id].get("DividendsPerShare|ttm", 0.0) + per_share
        if ex_date > today and ex_date <= today + timedelta(days=365):
            output[instrument_id]["DividendsYieldForward"] = output[instrument_id].get("DividendsYieldForward", 0.0) + per_share
    for instrument_id, years in yearly.items():
        if years:
            last_year = max(years)
            output[instrument_id]["DividendsPerShare|fy"] = years[last_year]
            last_quarter = max(
                (event_date for event_id, event_date, _amount in events if event_id == instrument_id and event_date),
                default=None,
            )
            if last_quarter:
                output[instrument_id]["DividendsPerShare|fq"] = sum(
                    float(amount)
                    for event_id, event_date, amount in events
                    if event_id == instrument_id and event_date and event_date.year == last_quarter.year
                    and (event_date.month - 1) // 3 == (last_quarter.month - 1) // 3
                )
    for instrument_id, values in output.items():
        price = prices.get(instrument_id)
        if price and price > 0:
            trailing = values.get("DividendsPerShare|ttm")
            if trailing is not None:
                values["DividendsYield|ttm"] = trailing / price * 100
            forward = values.get("DividendsYieldForward")
            if forward is not None:
                values["DividendsYieldForward"] = forward / price * 100
    return output


def get_stock_screener_page(
    *,
    market: str = "CN",
    rank: str = "all-stocks",
    category: str = "overview",
    search: str | None = None,
    sector: str | None = None,
    pe_max: float | None = None,
    dividend_min: float | None = None,
    market_cap_min: float | None = None,
    sort: str = "TickerUniversal",
    order: str = "asc",
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    """按筛选标签分页返回中国大陆或香港股票真实数据和可追溯来源时点。"""
    normalized_market = _normalize_screener_market(market)
    dim_model, quote_table, bar_model, index_bar_model, benchmark_symbol = _market_tables(normalized_market)
    if rank not in RANKS:
        raise ValueError("不支持的中国股票榜单")
    if category not in CATEGORY_FIELDS:
        raise ValueError("不支持的股票数据分类")
    if order not in {"asc", "desc"}:
        raise ValueError("排序方向只能为 asc 或 desc")
    if rank not in SUPPORTED_RANKS:
        # 现金及现金等价物尚未接入，不能用其他财务指标代替现金余额。
        notice = "本地基本面数据尚未采集货币资金或现金及现金等价物，暂时无法计算最多现金榜单。"
        return _unavailable_rank_response(rank, category, page, page_size, notice)

    universe, published_rows, snapshot_meta = published_market(normalized_market)
    quote_model = _published_quote_model(quote_table, published_rows)
    session_date = date.fromisoformat(snapshot_meta["session_date"])
    # 带行情时点的排序缓存必须随发布批次变化，避免新旧截面混用。
    cache_market = f"{normalized_market}:{snapshot_meta.get('snapshot_finished_at') or snapshot_meta.get('quote_as_of')}"
    latest_valuation = (
        select(DailyValuation.instrument_id, func.max(DailyValuation.trade_date).label("trade_date"))
        .where(DailyValuation.trade_date <= session_date)
        .group_by(DailyValuation.instrument_id)
        .subquery()
    )
    statement = (
        select(
            dim_model.symbol,
            dim_model.code,
            dim_model.market,
            dim_model.name,
            dim_model.currency,
            dim_model.sector,
            dim_model.industry,
            dim_model.source.label("dimension_source"),
            dim_model.fetched_at.label("dimension_fetched_at"),
            quote_model.price,
            quote_model.change_percent,
            quote_model.volume,
            quote_model.turnover,
            quote_model.as_of,
            quote_model.provider,
            quote_model.source_api,
            quote_model.fetched_at.label("quote_fetched_at"),
            InstrumentDimension.instrument_id,
            DailyValuation.market_cap,
            DailyValuation.pe_ttm,
            DailyValuation.pb,
            DailyValuation.ps_ttm,
            DailyValuation.dividend_yield_percent,
            DailyValuation.total_shares,
            DailyValuation.currency.label("valuation_currency"),
            DailyValuation.trade_date.label("valuation_date"),
            DailyValuation.source.label("valuation_source"),
        )
        .outerjoin(quote_model, quote_model.symbol == dim_model.symbol)
        .outerjoin(
            InstrumentDimension,
            and_(InstrumentDimension.symbol == dim_model.symbol, InstrumentDimension.instrument_type == "stock"),
        )
        .outerjoin(latest_valuation, latest_valuation.c.instrument_id == InstrumentDimension.instrument_id)
        .outerjoin(
            DailyValuation,
            and_(
                DailyValuation.instrument_id == latest_valuation.c.instrument_id,
                DailyValuation.trade_date == latest_valuation.c.trade_date,
            ),
        )
        .where(dim_model.is_active.is_(True))
    )
    if search and search.strip():
        needle = f"%{search.strip()}%"
        statement = statement.where(or_(dim_model.code.ilike(needle), dim_model.name.ilike(needle)))
    if sector and sector.strip():
        statement = statement.where(func.trim(dim_model.sector) == sector.strip())
    if market_cap_min is not None and market_cap_min > 0:
        statement = statement.where(DailyValuation.market_cap >= market_cap_min)
    if pe_max is not None and pe_max > 0:
        statement = statement.where(DailyValuation.pe_ttm > 0, DailyValuation.pe_ttm <= pe_max)

    trailing_dividend_sum = (
        select(func.sum(DividendEvent.cash_dividend_per_share))
        .where(
            DividendEvent.instrument_id == InstrumentDimension.instrument_id,
            DividendEvent.ex_date.is_not(None),
            DividendEvent.cash_dividend_per_share.is_not(None),
            DividendEvent.ex_date > session_date - timedelta(days=365),
            DividendEvent.ex_date <= session_date,
        )
        .correlate(InstrumentDimension)
        .scalar_subquery()
    )
    dividend_yield_expr = func.coalesce(
        DailyValuation.dividend_yield_percent,
        trailing_dividend_sum / func.nullif(quote_model.price, 0) * 100,
    )
    if dividend_min is not None and dividend_min > 0:
        statement = statement.where(dividend_yield_expr >= dividend_min)

    # 榜单规则使用当前已采集行情和估值字段；缺少对应字段的榜单仍可浏览，但不伪造排名。
    if rank == "gainers":
        statement = statement.where(quote_model.change_percent > 0)
    elif rank == "losers":
        statement = statement.where(quote_model.change_percent < 0)
    elif rank in {"large-cap", "small-cap"}:
        statement = statement.where(DailyValuation.market_cap.is_not(None))
    elif rank == "high-dividend":
        statement = statement.where(dividend_yield_expr > 0)
    elif rank == "active":
        statement = statement.where(quote_model.turnover.is_not(None))
    elif rank == "volume":
        statement = statement.where(quote_model.volume.is_not(None))

    rank_score_expression: Any | None = None
    rank_order = "desc"
    if rank in {"most-expensive", "penny-stocks"}:
        rank_score_expression = quote_model.price
        rank_order = "desc" if rank == "most-expensive" else "asc"
        statement = statement.where(quote_model.price.is_not(None))
    elif rank in {"overbought", "oversold"}:
        rank_score_expression = (
            select(TechnicalIndicator.value)
            .where(
                TechnicalIndicator.instrument_id == InstrumentDimension.instrument_id,
                TechnicalIndicator.interval == "1D",
                TechnicalIndicator.adjust_mode == "none",
                TechnicalIndicator.indicator_code == "RSI14",
                TechnicalIndicator.as_of <= _quote_trade_date_expression(quote_model),
                TechnicalIndicator.as_of >= date.today() - timedelta(days=45),
            )
            .order_by(TechnicalIndicator.as_of.desc())
            .limit(1)
            .correlate(InstrumentDimension)
            .scalar_subquery()
        )
        statement = statement.where(
            rank_score_expression >= 70 if rank == "overbought" else rank_score_expression <= 30
        )
        rank_order = "desc" if rank == "overbought" else "asc"
    elif rank == "unusual-volume":
        rank_score_expression = quote_model.volume / func.nullif(_relative_volume_expression(dim_model, quote_model, bar_model), 0)
        statement = statement.where(quote_model.volume_unit == "share", rank_score_expression.is_not(None))
    elif rank == "most-volatile":
        rank_score_expression = func.round(
            cast((quote_model.high - quote_model.low) / func.nullif(quote_model.low, 0), Numeric), 10
        )
        statement = statement.where(quote_model.low > 0, quote_model.high >= quote_model.low)
    elif rank == "high-beta":
        rank_score_expression = _beta_expression(dim_model, quote_model, bar_model, index_bar_model, benchmark_symbol)
    elif rank == "best-performing":
        reference_close = _performance_reference_lateral(dim_model, quote_model, bar_model)
        statement = statement.join(reference_close, true())
        rank_score_expression = (quote_model.price / func.nullif(reference_close.c.close, 0) - 1) * 100
        statement = statement.where(rank_score_expression.is_not(None))
    elif rank in {"ath", "atl", "52wk-high", "52wk-low"}:
        days_back = 365 if rank.startswith("52wk-") else None
        is_high_rank = rank in {"ath", "52wk-high"}
        extremes = _historical_extremes_lateral(days_back, dim_model, quote_model, bar_model)
        statement = statement.join(extremes, true())
        extreme_value = extremes.c.period_high if is_high_rank else extremes.c.period_low
        rank_score_expression = quote_model.price / func.nullif(extreme_value, 0)
        statement = statement.where(quote_model.price.is_not(None), extreme_value.is_not(None))
        if rank == "ath":
            statement = statement.where(rank_score_expression >= 1)
        elif rank == "atl":
            statement = statement.where(rank_score_expression <= 1)
        elif rank == "52wk-high":
            statement = statement.where(rank_score_expression >= 1)
        elif rank == "52wk-low":
            statement = statement.where(rank_score_expression <= 1)
        rank_order = "desc" if rank in {"ath", "52wk-high"} else "asc"

    sort_fields: dict[str, Any] = {
        "TickerUniversal": dim_model.code,
        "Price": quote_model.price,
        "Change|TimeResolution1D": quote_model.change_percent,
        "Volume|TimeResolution1D": quote_model.volume,
        "Turnover": quote_model.turnover,
        "MarketCap": DailyValuation.market_cap,
        "PriceToEarnings": DailyValuation.pe_ttm,
        "PriceToBook": DailyValuation.pb,
        "PriceToSales": DailyValuation.ps_ttm,
        "DividendsYield|ttm": dividend_yield_expr,
        "Sector": dim_model.sector,
        "industry": dim_model.industry,
    }
    financial_code = FINANCIAL_SORT_FIELDS.get(sort)
    if financial_code:
        sort_fields[sort] = (
            select(FinancialMetricValue.metric_value)
            .join(FinancialReport, FinancialReport.report_id == FinancialMetricValue.report_id)
            .where(
                FinancialReport.instrument_id == InstrumentDimension.instrument_id,
                FinancialMetricValue.metric_code == financial_code,
                FinancialMetricValue.segment_code == "consolidated",
            )
            .order_by(FinancialReport.report_period.desc(), FinancialReport.report_id.desc())
            .limit(1)
            .scalar_subquery()
        )
    if rank == "gainers":
        sort, order = "Change|TimeResolution1D", "desc"
    elif rank == "losers":
        sort, order = "Change|TimeResolution1D", "asc"
    elif rank in {"large-cap", "small-cap"}:
        sort, order = "MarketCap", "desc" if rank == "large-cap" else "asc"
    elif rank == "active":
        sort, order = "Turnover", "desc"
    elif rank == "volume":
        sort, order = "Volume|TimeResolution1D", "desc"
    elif rank == "high-dividend":
        sort, order = "DividendsYield|ttm", "desc"
    if rank_score_expression is not None:
        order = rank_order
        sort_expression = rank_score_expression
    else:
        sort_expression = sort_fields.get(sort, dim_model.code)
    ordering = sort_expression.desc().nullslast() if order == "desc" else sort_expression.asc().nullslast()
    statement = statement.order_by(ordering, dim_model.symbol.asc())

    with get_session_factory()() as session:
        rank_scores: dict[int, float] = {}
        if rank in FINANCIAL_RANKS:
            cached_scores = _get_rank_score_cache(cache_market, rank, search)
            if cached_scores is None:
                ranked_ids, rank_scores = _financial_rank_scores(session, rank, search, dim_model)
                _set_rank_score_cache(cache_market, rank, search, ranked_ids, rank_scores)
            else:
                ranked_ids, rank_scores = cached_scores
            if rank in {"largest-employers", "highest-profit-per-employee", "highest-revenue-per-employee"} and not rank_scores:
                notice = "公司员工人数尚未接入本地公司资料，暂时无法计算该榜单。"
                return _unavailable_rank_response(rank, category, page, page_size, notice)
            total = len(ranked_ids)
            page_ids = ranked_ids[(page - 1) * page_size: page * page_size]
        elif rank_score_expression is not None:
            cached_scores = _get_rank_score_cache(cache_market, rank, search)
            if cached_scores is None:
                rank_score_column = rank_score_expression.label("rank_score")
                rank_score_order = (
                    rank_score_column.desc().nullslast()
                    if rank_order == "desc"
                    else rank_score_column.asc().nullslast()
                )
                ranked_statement = statement.with_only_columns(
                    InstrumentDimension.instrument_id,
                    rank_score_column,
                    maintain_column_froms=True,
                ).order_by(None).order_by(rank_score_order, dim_model.symbol.asc())
                ranked_rows = session.execute(ranked_statement).all()
                ranked_ids = [instrument_id for instrument_id, score in ranked_rows if instrument_id is not None and score is not None]
                rank_scores = {
                    instrument_id: float(score)
                    for instrument_id, score in ranked_rows
                    if instrument_id is not None and score is not None
                }
                _set_rank_score_cache(cache_market, rank, search, ranked_ids, rank_scores)
            else:
                ranked_ids, rank_scores = cached_scores
            total = len(ranked_ids)
            page_ids = ranked_ids[(page - 1) * page_size: page * page_size]
        else:
            count_statement = select(func.count()).select_from(statement.order_by(None).subquery())
            total = session.scalar(count_statement) or 0
            rows = session.execute(statement.offset((page - 1) * page_size).limit(page_size)).mappings().all()

        if rank in FINANCIAL_RANKS or rank_score_expression is not None:
            if page_ids:
                page_order = case(
                    {instrument_id: index for index, instrument_id in enumerate(page_ids)},
                    value=InstrumentDimension.instrument_id,
                )
                page_statement = statement.where(
                    InstrumentDimension.instrument_id.in_(page_ids)
                ).order_by(None).order_by(page_order)
                rows = session.execute(page_statement).mappings().all()
            else:
                rows = []
        symbols = [row["symbol"] for row in rows]
        quote_dates = {
            row["symbol"]: quote_date
            for row in rows
            if (quote_date := _quote_trade_date(row["as_of"])) is not None
        }
        instrument_ids = [row["instrument_id"] for row in rows if row["instrument_id"] is not None]
        # 只读取当前标签需要的财报指标，行情与技术页不扫描不相关的财务历史。
        requested_metrics: set[str] = set()
        if category == "overview":
            requested_metrics.update({"eps_diluted"})
        elif category == "profitability":
            requested_metrics.update({"revenue", "gross_profit", "cost_of_revenue", "operating_income", "net_profit"})
        elif category == "incomeStatement":
            requested_metrics.update({"revenue", "gross_profit", "cost_of_revenue", "operating_income", "net_profit", "eps_diluted"})
        elif category == "balanceSheet":
            requested_metrics.update({"total_assets", "total_liabilities", "total_equity", "current_ratio", "quick_ratio"})
        elif category == "cashFlow":
            requested_metrics.update({"operating_cash_flow"})
        if rank == "highest-net-income":
            requested_metrics.add("net_profit")
        elif rank in {"highest-profit-per-employee"}:
            requested_metrics.add("net_profit")
        elif rank in {"highest-revenue", "highest-revenue-per-employee"}:
            requested_metrics.add("revenue")
        financial, latest_report_dates = _financial_history(session, instrument_ids, requested_metrics)
        history = _daily_history(session, symbols, category, quote_dates, bar_model)
        technical, ratings = _technical_values(session, instrument_ids, quote_model) if category == "technicals" else ({}, {})
        prices = {row["instrument_id"]: _number(row["price"]) for row in rows if row["instrument_id"] is not None}
        dividends = _dividend_values(session, instrument_ids, prices) if category == "dividends" or category == "overview" else {}
        try:
            from app.modules.instruments.logos import local_logo_urls

            logo_urls = local_logo_urls(symbols)
        except Exception:
            logo_urls = {}
        volume_rows = session.execute(
            select(bar_model.symbol, bar_model.trade_date, bar_model.volume)
            .where(
                bar_model.symbol.in_(symbols),
                bar_model.adjust_mode == "none",
                bar_model.trade_date >= date.today() - timedelta(days=45),
            )
            .order_by(bar_model.symbol, bar_model.trade_date.desc())
        ).all() if category == "overview" else []
        volume_history: dict[str, list[tuple[date, float]]] = defaultdict(list)
        for symbol, trade_date, volume in volume_rows:
            if len(volume_history[symbol]) < 25 and volume is not None:
                volume_history[symbol].append((trade_date, float(volume)))

    items: list[dict[str, Any]] = []
    quote_provenance: list[dict[str, Any]] = []
    for row in rows:
        instrument_id = row["instrument_id"]
        price = _number(row["price"])
        market_cap = _number(row["market_cap"])
        metric_values = financial.get(instrument_id, {}) if instrument_id is not None else {}
        item: dict[str, Any] = {
            "symbol": row["symbol"], "code": row["code"], "name": row["name"], "market": row["market"],
            "currency": row["currency"], "sector": row["sector"], "industry": row["industry"],
            "price": price, "change_percent": _number(row["change_percent"]), "volume": _number(row["volume"]),
            "turnover": _number(row["turnover"]), "market_cap": market_cap,
            "pe_ttm": _number(row["pe_ttm"]), "pb": _number(row["pb"]), "ps_ttm": _number(row["ps_ttm"]),
            "currency_valuation": row["valuation_currency"], "logo_url": logo_urls.get(row["symbol"]),
            "valuation_date": row["valuation_date"], "valuation_source": row["valuation_source"],
            "report_period": latest_report_dates.get(instrument_id).isoformat() if instrument_id in latest_report_dates else None,
            "metrics": {},
        }
        if instrument_id in rank_scores:
            item["rank_score"] = rank_scores[instrument_id]
        values = item["metrics"]
        values.update({
            "Price": price,
            "Change|TimeResolution1D": _number(row["change_percent"]),
            "Volume|TimeResolution1D": _number(row["volume"]),
            "Turnover": _number(row["turnover"]),
            "MarketCap": market_cap,
            "PriceToEarnings": _number(row["pe_ttm"]),
            "PriceToBook": _number(row["pb"]),
            "PriceToSales": _number(row["ps_ttm"]),
            "DividendsYield|ttm": _number(row["dividend_yield_percent"]),
            "Sector": row["sector"],
            "industry": row["industry"],
        })
        if price is not None:
            performance = _performance_values(history.get(row["symbol"], []), price)
            values.update(performance)
            one_year_close = _period_close(history.get(row["symbol"], []), date.today() - timedelta(days=365))
            shares = _number(row["total_shares"])
            if market_cap and one_year_close and shares:
                previous_market_cap = one_year_close * shares
                values["MarketCapPerf|Interval1Y"] = (market_cap / previous_market_cap - 1) * 100 if previous_market_cap else None
        if category == "overview":
            quote_day = str(row["as_of"] or "")[:10]
            prior_volumes = [volume for trade_day, volume in volume_history.get(row["symbol"], []) if trade_day.isoformat() < quote_day][:10]
            average_volume = sum(prior_volumes) / 10 if len(prior_volumes) == 10 else None
            current_volume = _number(row["volume"])
            values["RelativeVolume|TimeResolution1D"] = current_volume / average_volume if current_volume is not None and average_volume else None
        for field, code in FINANCIAL_FIELD_CODES.items():
            if field.endswith("|fq") and code in metric_values:
                values[field] = metric_values[code]
            elif field.endswith("|ttm") and f"{code}__ttm" in metric_values:
                values[field] = metric_values[f"{code}__ttm"]
        # EPS 和收入增长使用相邻报告期计算的 TTM 值，不以单季或累计值冒充。
        eps_ttm = metric_values.get("eps_diluted__ttm")
        eps_prior_ttm = metric_values.get("eps_diluted__prior_ttm")
        if eps_ttm is not None:
            values["EpsDiluted|ttm"] = eps_ttm
        if eps_ttm is not None and eps_prior_ttm not in (None, 0):
            values["EpsDilutedGrowth|YoYTTM"] = (eps_ttm / eps_prior_ttm - 1) * 100
        revenue_ttm = metric_values.get("revenue__ttm")
        gross_profit_ttm = metric_values.get("gross_profit__ttm")
        if gross_profit_ttm is None and revenue_ttm is not None and metric_values.get("cost_of_revenue__ttm") is not None:
            gross_profit_ttm = revenue_ttm - metric_values["cost_of_revenue__ttm"]
        net_profit_ttm = metric_values.get("net_profit__ttm")
        if revenue_ttm and gross_profit_ttm is not None:
            values["GrossMargin|ttm"] = gross_profit_ttm / revenue_ttm * 100
        if revenue_ttm and net_profit_ttm is not None:
            values["NetMargin|ttm"] = net_profit_ttm / revenue_ttm * 100
        operating_income_ttm = metric_values.get("operating_income__ttm")
        if revenue_ttm and operating_income_ttm is not None:
            values["OperatingMargin|ttm"] = operating_income_ttm / revenue_ttm * 100
        prior_revenue_ttm = metric_values.get("revenue__prior_ttm")
        if revenue_ttm is not None and prior_revenue_ttm not in (None, 0):
            values["RevenueGrowth|YoYTTM"] = (revenue_ttm / prior_revenue_ttm - 1) * 100
        for field, code in FINANCIAL_FIELD_CODES.items():
            if field.endswith("|ttm") and code in {"gross_profit", "net_profit", "revenue", "operating_cash_flow"}:
                if f"{code}__ttm" in metric_values:
                    values[field] = metric_values[f"{code}__ttm"]
        values["RecentFiscalPeriod|current"] = item["report_period"]
        values["FiscalPeriodEndDate|current"] = item["report_period"]
        values.update(dividends.get(instrument_id, {}))
        if category == "technicals" and instrument_id is not None:
            for field, code in TECHNICAL_CODES.items():
                if code in technical.get(instrument_id, {}):
                    values[field] = technical[instrument_id][code]
            rating = ratings.get(instrument_id)
            if rating is not None:
                def rating_label(buy: int, neutral: int, sell: int) -> str:
                    """把本地技术计数映射成评级文字。"""
                    total_count = buy + neutral + sell
                    if not total_count:
                        return "—"
                    score = (buy - sell) / total_count
                    return "买入" if score > 0.2 else "卖出" if score < -0.2 else "中立"

                values["TechnicalRating|TimeResolution1D"] = rating_label(rating.overall_buy, rating.overall_neutral, rating.overall_sell)
                values["RatingMa|TimeResolution1D"] = rating_label(rating.ma_buy, rating.ma_neutral, rating.ma_sell)
                values["RatingOscillators|TimeResolution1D"] = rating_label(rating.oscillator_buy, rating.oscillator_neutral, rating.oscillator_sell)
        if instrument_id is not None and market_cap and metric_values.get("net_profit__ttm"):
            # 以 TTM 净利润和估值表中的总市值计算盈利能力榜单所需的可比 P/E。
            values.setdefault("PriceToEarnings", row["pe_ttm"])
        rank_display = RANK_DISPLAY_FIELDS.get(rank)
        if rank_display:
            rank_field, _rank_label, scale = rank_display
            rank_value = rank_scores.get(instrument_id) if instrument_id is not None else None
            if rank_value is None:
                rank_value = values.get(rank_field)
            if rank_value is not None:
                values[rank_field] = rank_value * scale
        items.append(item)
        if row["provider"] or row["quote_fetched_at"]:
            quote_provenance.append({
                "provider": row["provider"], "source_api": row["source_api"],
                "as_of": row["as_of"], "fetched_at": row["quote_fetched_at"],
            })

    with get_session_factory()() as session:
        available_sectors = [
            s for s in session.scalars(
                select(func.distinct(func.trim(dim_model.sector)))
                .where(dim_model.is_active.is_(True), func.nullif(func.trim(dim_model.sector), "").is_not(None))
                .order_by(func.trim(dim_model.sector))
            ).all()
            if s
        ]
    data = {
        "items": items,
        "columns": _rank_columns(category, rank),
        "category": category,
        "rank": rank,
        "rank_available": True,
        "rank_notice": None,
        "rank_methodology": RANK_METHODOLOGIES.get(rank),
        "available_sectors": available_sectors,
        "total": total,
        "page": page,
        "page_size": page_size,
        "has_more": page * page_size < total,
        "snapshot": {**snapshot_meta, "universe_count": len(universe), "ranked_count": len(published_rows),
                     "is_partial": len(published_rows) < len(universe)},
        "coverage": {
            "quote_count": sum(item["price"] is not None for item in items),
            "valuation_count": sum(item["market_cap"] is not None for item in items),
            "financial_count": sum(item["report_period"] is not None for item in items),
        },
        "provenance": quote_provenance,
    }
    fetched_times = []
    for item in quote_provenance:
        try:
            timestamp = datetime.fromisoformat(str(item["fetched_at"]).replace("Z", "+00:00"))
            fetched_times.append(timestamp if timestamp.tzinfo else timestamp.replace(tzinfo=timezone.utc))
        except (TypeError, ValueError):
            continue
    latest_fetch = max(fetched_times, default=None)
    stale = snapshot_meta["snapshot_stale"]
    return {
        "data": data,
        "status": "success" if items else "stale",
        "source": "backend",
        "as_of": snapshot_meta.get("quote_as_of"),
        "updated_at": max((str(item["fetched_at"]) for item in quote_provenance if item.get("fetched_at")), default=None),
        "data_mode": "stale_cache" if items and stale else "delayed" if items else "unavailable",
        "provider": "；".join(dict.fromkeys(item["provider"] for item in quote_provenance if item.get("provider"))) or "本地数据库",
        "source_api": " + ".join(dict.fromkeys(item["source_api"] for item in quote_provenance if item.get("source_api"))) or "postgresql",
        "fetched_at": latest_fetch.isoformat() if latest_fetch else None,
        "warning": "当前展示最近一次本地报价；来源时间超过 36 小时。" if items and stale else None,
    }

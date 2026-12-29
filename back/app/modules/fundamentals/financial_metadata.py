"""Verified normalized financial indicator definitions, with source-specific units."""
from __future__ import annotations

# Stable code -> Chinese label, financial statement group, unit.
SPECS={
    "cost_of_revenue":("营业成本","income","currency"),
    "gross_profit":("毛利润","income","currency"),
    "net_profit_excluding_nonrecurring":("扣除非经常性损益后净利润","income","currency"),
    "total_equity":("归属权益及净资产","balance","currency"),
    "goodwill":("商誉","balance","currency"),
    "book_value_per_share":("每股净资产","per_share","currency_per_share"),
    "operating_cash_flow_per_share":("每股经营现金流","per_share","currency_per_share"),
    "eps_ttm":("每股收益 TTM","per_share","currency_per_share"),
    "gross_margin_percent":("毛利率","profitability","percent"),
    "net_margin_percent":("销售净利率","profitability","percent"),
    "operating_margin_percent":("营业利润率","profitability","percent"),
    "debt_asset_ratio_percent":("资产负债率","solvency","percent"),
    "revenue_yoy_percent":("营业收入同比增长","growth","percent"),
    "parent_profit_yoy_percent":("归母净利润同比增长","growth","percent"),
    "gross_profit_yoy_percent":("毛利润同比增长","growth","percent"),
    "roa_percent":("总资产收益率","profitability","percent"),
    "roic_percent":("投入资本回报率","profitability","percent"),
    "current_ratio":("流动比率","solvency","ratio"),
    "quick_ratio":("速动比率","solvency","ratio"),
    "equity_multiplier":("权益乘数","solvency","ratio"),
    "total_asset_turnover":("总资产周转率","operations","ratio"),
    "operating_cash_flow_to_revenue_ratio":("经营现金净流入/营业收入","cashflow","ratio"),
    "operating_cash_flow_to_sales_percent":("经营现金流/销售收入百分比","cashflow","percent"),
    "effective_tax_rate_percent":("有效所得税率","profitability","percent"),
}
A_EXTRA_METRICS={
    ("常用指标","营业成本"):"cost_of_revenue",
    ("常用指标","扣非净利润"):"net_profit_excluding_nonrecurring",
    ("常用指标","股东权益合计(净资产)"):"total_equity",
    ("常用指标","商誉"):"goodwill",
    ("常用指标","每股净资产"):"book_value_per_share",
    ("常用指标","每股现金流"):"operating_cash_flow_per_share",
    ("常用指标","毛利率"):"gross_margin_percent",
    ("常用指标","销售净利率"):"net_margin_percent",
    ("常用指标","资产负债率"):"debt_asset_ratio_percent",
    ("成长能力","营业总收入增长率"):"revenue_yoy_percent",
    ("成长能力","归属母公司净利润增长率"):"parent_profit_yoy_percent",
    ("盈利能力","总资产净利率_平均"):"roa_percent",
    ("盈利能力","营业利润率"):"operating_margin_percent",
    ("财务风险","流动比率"):"current_ratio",
    ("财务风险","速动比率"):"quick_ratio",
    ("财务风险","权益乘数"):"equity_multiplier",
    ("营运能力","总资产周转率"):"total_asset_turnover",
    ("收益质量","经营活动净现金/销售收入"):"operating_cash_flow_to_revenue_ratio",
}
HK_EXTRA_METRICS={
    "GROSS_PROFIT":"gross_profit",
    "GROSS_PROFIT_YOY":"gross_profit_yoy_percent",
    "GROSS_PROFIT_RATIO":"gross_margin_percent",
    "NET_PROFIT_RATIO":"net_margin_percent",
    "OPERATE_INCOME_YOY":"revenue_yoy_percent",
    "HOLDER_PROFIT_YOY":"parent_profit_yoy_percent",
    "BPS":"book_value_per_share",
    "EPS_TTM":"eps_ttm",
    "PER_NETCASH_OPERATE":"operating_cash_flow_per_share",
    "DEBT_ASSET_RATIO":"debt_asset_ratio_percent",
    "CURRENT_RATIO":"current_ratio",
    "ROA":"roa_percent",
    "ROIC_YEARLY":"roic_percent",
    "OCF_SALES":"operating_cash_flow_to_sales_percent",
    "TAX_EBT":"effective_tax_rate_percent",
}

def unit_for_metric(code):
    spec=SPECS.get(code)
    if spec is not None:return spec[2]
    if code=="roe":return "percent"
    if code.startswith("eps_"):return "currency_per_share"
    return "currency"

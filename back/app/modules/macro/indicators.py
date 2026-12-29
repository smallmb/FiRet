"""宏观业务指标目录、展示分组和派生指标定义。"""

# 采集任务归宏观业务模块所有；供应商字段名及数据解析由数据源适配器维护。
INDICATORS_BY_TASK = {
    "macro_china_gdp": [
        ("gdp", "年内累计国内生产总值", "万亿元", "quarter"),
        ("gdp_yoy", "GDP累计同比增长", "%", "quarter"),
    ],
    "macro_china_cpi": [
        ("cpi_index", "居民消费价格指数", "点", "month"),
        ("cpi_yoy", "CPI同比", "%", "month"),
        ("cpi_mom", "CPI环比", "%", "month"),
    ],
    "macro_china_ppi": [("ppi_yoy", "PPI同比", "%", "month")],
    "macro_china_urban_unemployment": [
        ("unemployment", "城镇调查失业率", "%", "month"),
    ],
    "macro_china_national_tax_receipts": [
        ("tax", "全国税收收入", "亿元", "quarter"),
        ("tax_yoy", "税收收入同比", "%", "quarter"),
    ],
    "macro_china_czsr": [("gov_revenue", "全国财政收入", "万亿元", "month")],
    "macro_china_lpr": [
        ("lpr1", "1年期LPR", "%", "release"),
        ("lpr5", "5年期LPR", "%", "release"),
    ],
    "macro_china_nbs_gdp": [
        ("gdp_annual", "年度国内生产总值", "万亿元", "year"),
        ("gni_annual", "国民总收入", "万亿元", "year"),
        ("gdp_per_capita", "人均国内生产总值", "元/人", "year"),
    ],
    "macro_china_nbs_quarterly_gdp": [
        ("manufacturing_gdp", "制造业增加值（累计）", "万亿元", "quarter"),
        ("service_gdp", "第三产业增加值（累计）", "万亿元", "quarter"),
        ("construction_gdp", "建筑业增加值（累计）", "万亿元", "quarter"),
        ("transport_gdp", "交通运输、仓储和邮政业增加值（累计）", "万亿元", "quarter"),
        ("agriculture_gdp", "农林牧渔业增加值（累计）", "万亿元", "quarter"),
    ],
    "macro_china_nbs_employment": [
        ("employment", "就业人员", "百万人", "year"),
    ],
    "macro_china_nbs_labor": [
        ("registered_unemployment", "城镇登记失业人员", "百万人", "year"),
        ("registered_unemployment_rate", "城镇登记失业率", "%", "year"),
    ],
    "macro_china_nbs_wage": [
        ("average_wage", "城镇非私营单位平均工资", "元/年", "year"),
    ],
    "macro_china_nbs_budget": [
        ("gov_budget_revenue", "一般公共预算收入", "万亿元", "year"),
        ("gov_budget_spending", "一般公共预算支出", "万亿元", "year"),
        ("gov_budget_balance", "一般公共预算收支差额", "万亿元", "year"),
    ],
    "macro_china_nbs_debt": [
        ("central_debt_balance", "中央财政债务余额", "万亿元", "year"),
    ],
}

# 保留历史常量名，旧导入方可继续按任务取得业务指标目录。
SPECS = INDICATORS_BY_TASK

# 目录信息由接口按字段编码补充，不增加数据库列或迁移。
DISPLAY_META = {
    "gdp": ("economy-gdp", 1),
    "gdp_annual": ("economy-gdp", 2),
    "gni_annual": ("economy-gdp", 3),
    "gdp_per_capita": ("economy-gdp", 4),
    "gdp_yoy": ("economy-gdp", 5),
    "gdp_nominal_yoy": ("economy-gdp", 6),
    "manufacturing_gdp": ("economy-gdp", 7),
    "service_gdp": ("economy-gdp", 8),
    "construction_gdp": ("economy-gdp", 9),
    "transport_gdp": ("economy-gdp", 10),
    "agriculture_gdp": ("economy-gdp", 11),
    "gov_revenue": ("economy-government", 1),
    "gov_budget_spending": ("economy-government", 2),
    "gov_budget_balance": ("economy-government", 3),
    "central_debt_gdp": ("economy-government", 4),
    "cpi_mom": ("economy-price", 1),
    "cpi_yoy": ("economy-price", 2),
    "ppi_yoy": ("economy-price", 4),
    "cpi_index": ("economy-price", 6),
    "employment": ("economy-labor", 1),
    "registered_unemployment": ("economy-labor", 2),
    "unemployment": ("economy-labor", 3),
    "average_wage": ("economy-labor", 5),
}

# 这些派生序列由宏观业务模块计算并写入宏观事实表。
DERIVED_SPECS = {
    "gdp_nominal_yoy": (
        "名义GDP同比增长率", "%", "year", "macro_derived:annual_nominal_gdp_growth"
    ),
    "central_debt_gdp": (
        "中央财政债务/GDP", "%", "year", "macro_derived:central_debt_to_gdp"
    ),
}

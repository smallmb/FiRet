"""为当前数据库缺少中文注释的表和字段补充说明。"""

from alembic import op


revision = "20261125_0019"
down_revision = "20261125_0018"
branch_labels = None
depends_on = None


TABLE_COMMENTS = {
    "dim_industry_scheme": "分类方案维度表，登记分类体系来源、适用市场、语言、版本和同步状态。",
    "dim_company_profile": "公司档案维度表，保存发行人名称、官网、行业及其他相对稳定的公司资料。",
    "fact_shareholder_holding": "股东持仓事实表，按证券、报告日期、持有人和来源记录持股数量及比例。",
    "fact_technical_indicator": "技术指标事实表，保存按证券、日期、周期和指标代码计算的指标值与信号。",
    "fact_technical_rating": "技术评级事实表，汇总振荡指标、移动平均线和综合信号的买入、中性及卖出数量。",
    "fact_news_sentiment": "新闻情绪分析事实表，保存模型对新闻的情绪判断、置信度、证据和分析范围。",
    "dim_macro_indicator": "宏观指标维度表，定义宏观指标代码、名称、单位、频率和数据来源。",
    "fact_macro_observation": "宏观指标观测事实表，按指标和统计期保存宏观指标数值。",
    "rel_index_constituent": "指数成分关系表，保存指数成分证券、成分快照日期和来源生效日期。",
    "fact_index_breadth_daily": "指数市场广度日汇总表，保存指数在交易日对应的市场广度计算结果。",
    "dim_industry": "行业分类节点维度表，使用父子层级统一保存板块、行业及旧分类节点。",
    "rel_instrument_industry": "证券行业当前归属关系表，记录证券在各分类方案下所属的行业节点。",
    "rel_industry_mapping": "分类节点映射关系表，保存不同分类方案之间经过审核的节点对应关系。",
    "dim_security_listing": "证券上市资料维度表，保存上市日期、ISIN、证券类型、上市板块和每手股数。",
    "fact_dividend_event": "证券分红事件事实表，记录报告期、公告日、除息日、派息金额及来源描述。",
    "collector_task": "采集任务队列表，管理证券采集任务的优先级、执行租约、重试及完成状态。",
    "market_community_trend": "社区热度排名快照表，保存各市场的证券排名、名称、标识图片和采集时间。",
    "market_breadth_snapshot": "市场广度最新快照表，按市场保存最近一次成功计算的广度指标集合。",
    "fact_industry_daily": "板块和行业每日统计事实表，保存分类节点的市值、表现、成交、成分数量及统计口径。",
    "hist_instrument_industry": "证券行业归属历史表，保存来源提供的证券分类有效区间及本系统观察记录。",
}


COLUMN_COMMENTS = {
    "dim_industry_scheme": {
        "scheme_code": "分类方案的稳定代码，例如 tradingview_cn 或 hk_em_profile。",
        "name": "分类方案的显示名称。",
        "source": "分类数据提供方或分类体系名称。",
        "market_scope": "该分类方案适用的市场范围，例如 CN 或 HK。",
        "taxonomy_version": "来源提供的分类版本；没有正式版本时可记录本地快照标识。",
        "locale": "分类名称所使用的语言区域，例如 zh-CN。",
        "methodology": "分类口径、来源规则或节点映射方法说明。",
        "source_url": "分类方案对应的来源页面或数据文件地址。",
        "last_synced_at": "本系统最近一次成功同步该分类方案的时间。",
        "is_active": "该分类方案当前是否启用。",
    },
    "dim_company_profile": {
        "instrument_id": "关联统一证券维度的证券主键。",
        "legal_name": "公司注册或法定名称。",
        "english_name": "公司英文名称。",
        "website": "公司官方网站地址。",
        "founded_on": "公司成立日期。",
        "headquarters": "公司总部所在地。",
        "industry": "来源提供的公司当前行业名称。",
        "employee_count": "来源提供的公司员工人数。",
        "description": "公司业务简介或来源说明。",
        "source_api": "公司档案数据来源接口标识。",
        "fetched_at": "本系统获取或更新公司档案的时间。",
    },
    "fact_shareholder_holding": {
        "holding_id": "股东持仓记录主键。",
        "instrument_id": "关联统一证券维度的证券主键。",
        "report_date": "该持仓记录对应的报告期或数据日期。",
        "holder_name": "股东或持有人名称。",
        "shares": "该股东持有的股份数量。",
        "holding_percent": "来源提供的持股比例。",
        "source_api": "股东持仓数据来源接口标识。",
        "fetched_at": "本系统获取或更新持仓记录的时间。",
    },
    "fact_technical_indicator": {
        "result_id": "技术指标计算结果主键。",
        "instrument_id": "关联统一证券维度的证券主键。",
        "as_of": "技术指标对应的计算日期。",
        "interval": "技术指标计算周期，例如日线或周线。",
        "adjust_mode": "计算所用行情的复权方式。",
        "indicator_code": "技术指标的稳定代码。",
        "value": "该技术指标计算得到的数值。",
        "signal": "指标信号方向，-1、0、1 分别表示卖出、中性、买入。",
        "calculation_version": "指标计算逻辑的版本号。",
        "calculated_at": "本系统完成该指标计算的时间。",
    },
    "fact_technical_rating": {
        "rating_id": "技术评级汇总记录主键。",
        "instrument_id": "关联统一证券维度的证券主键。",
        "as_of": "技术评级对应的计算日期。",
        "interval": "技术评级计算周期，例如日线或周线。",
        "adjust_mode": "计算所用行情的复权方式。",
        "oscillator_buy": "振荡指标给出的买入信号数量。",
        "oscillator_neutral": "振荡指标给出的中性信号数量。",
        "oscillator_sell": "振荡指标给出的卖出信号数量。",
        "ma_buy": "移动平均线指标给出的买入信号数量。",
        "ma_neutral": "移动平均线指标给出的中性信号数量。",
        "ma_sell": "移动平均线指标给出的卖出信号数量。",
        "overall_buy": "综合技术指标给出的买入信号数量。",
        "overall_neutral": "综合技术指标给出的中性信号数量。",
        "overall_sell": "综合技术指标给出的卖出信号数量。",
        "overall_score": "综合技术信号的标准化评分。",
        "calculation_version": "技术评级计算逻辑的版本号。",
        "calculated_at": "本系统完成该评级计算的时间。",
    },
    "fact_news_sentiment": {
        "sentiment_id": "新闻情绪分析记录主键。",
        "article_id": "关联新闻文章事实表的文章主键。",
        "model_name": "执行情绪分析的模型名称或版本。",
        "prompt_version": "本次分析所用提示词版本。",
        "sentiment_label": "情绪分类结果，例如 positive、neutral 或 negative。",
        "confidence": "模型对情绪分类结果的置信度，范围为 0 到 1。",
        "evidence": "支持情绪判断的原文证据或说明。",
        "analyzed_text_scope": "本次分析使用的文本范围，例如标题或摘要。",
        "analyzed_at": "本系统完成新闻情绪分析的时间。",
    },
    "dim_macro_indicator": {
        "code": "宏观指标的稳定代码。",
        "name": "宏观指标显示名称。",
        "unit": "宏观指标数值的计量单位。",
        "frequency": "宏观指标的统计频率，例如月度或季度。",
        "source_api": "宏观指标数据来源接口标识。",
    },
    "fact_macro_observation": {
        "code": "关联宏观指标维度的指标代码。",
        "period_end": "该观测值所属统计期的结束日期。",
        "period_label": "来源提供的统计期标签。",
        "value": "该统计期对应的宏观指标数值。",
        "fetched_at": "本系统获取该宏观指标观测值的时间。",
    },
    "rel_index_constituent": {
        "index_symbol": "指数的系统代码。",
        "symbol": "指数成分证券的系统代码。",
        "snapshot_date": "本次成分名单快照日期。",
        "source_api": "指数成分名单来源接口标识。",
        "effective_date": "来源明确提供的成分名单生效日期。",
        "fetched_at": "本系统获取该成分名单记录的时间。",
    },
    "fact_index_breadth_daily": {
        "index_symbol": "市场广度统计所对应的指数代码。",
        "trade_date": "市场广度指标对应的交易日期。",
        "payload": "该交易日的市场广度指标集合，以 JSON 格式保存。",
        "computed_at": "本系统计算该市场广度结果的时间。",
    },
    "dim_industry": {
        "industry_id": "板块、行业或旧分类节点的主键。",
        "scheme_code": "该分类节点所属的分类方案代码。",
        "name": "分类节点名称。",
        "parent_id": "父分类节点主键；行业节点通常指向所属板块。",
        "name_en": "分类节点英文名称。",
        "description": "分类节点的业务说明。",
        "display_order": "分类节点在页面中的展示顺序。",
        "valid_from": "来源明确提供的分类节点生效日期。",
        "valid_to": "来源明确提供的分类节点失效日期。",
        "is_active": "该分类节点当前是否有效。",
    },
    "rel_instrument_industry": {
        "instrument_id": "关联统一证券维度的证券主键。",
        "scheme_code": "本条证券归属使用的分类方案代码。",
        "industry_id": "证券当前所属的行业分类节点主键。",
        "observed_at": "本系统观察到或更新该归属的时间。",
        "source_api": "证券行业归属数据来源接口标识。",
        "source_record_id": "来源系统中的证券或归属记录标识。",
        "confidence": "来源或映射可信度，范围为 0 到 1。",
        "is_primary": "该归属是否为证券在此方案下的主要归属。",
        "valid_from": "来源明确提供的归属生效日期。",
        "valid_to": "来源明确提供的归属失效日期。",
    },
    "rel_industry_mapping": {
        "source_id": "来源分类体系中的节点主键。",
        "target_id": "目标分类体系中的对应节点主键。",
        "reviewed_at": "本次分类映射审核时间。",
        "mapping_status": "映射状态，例如待审核、已通过或已拒绝。",
        "mapping_method": "分类节点之间的映射方法或审核说明。",
        "confidence": "映射可信度，范围为 0 到 1。",
        "reviewed_by": "执行审核的人员或审核流程标识。",
        "valid_from": "该映射关系的生效日期。",
        "valid_to": "该映射关系的失效日期。",
    },
    "dim_security_listing": {
        "instrument_id": "关联统一证券维度的证券主键。",
        "listing_date": "证券上市日期。",
        "isin": "国际证券识别编码。",
        "security_type": "来源提供的证券类别。",
        "board": "证券上市板块或交易板块名称。",
        "board_lot": "港股每手股数；不适用或未知时为空。",
        "source_api": "上市资料数据来源接口标识。",
        "fetched_at": "本系统获取或更新上市资料的时间。",
    },
    "fact_dividend_event": {
        "event_id": "分红事件记录主键。",
        "instrument_id": "关联统一证券维度的证券主键。",
        "event_hash": "依据证券和分红事件信息生成的去重标识。",
        "report_period": "该分红方案所属的财务报告期。",
        "announced_on": "分红方案公告日期。",
        "ex_date": "除权除息日期。",
        "record_date": "股权登记日期。",
        "payable_on": "股息预计或实际支付日期。",
        "distribution_type": "分红或派息方案类型。",
        "cash_dividend_per_share": "每股现金股息金额。",
        "currency": "每股现金股息使用的币种。",
        "raw_description": "来源提供的原始分红方案描述。",
        "source_api": "分红事件数据来源接口标识。",
        "fetched_at": "本系统获取或更新分红事件的时间。",
    },
    "collector_task": {
        "symbol": "采集任务目标证券的系统代码。",
        "kind": "采集任务类型。",
        "market": "任务所属市场代码。",
        "priority": "任务调度优先级，具体排序规则由采集调度器决定。",
        "status": "任务当前状态，例如待执行、运行中、成功或失败。",
        "attempts": "任务已执行或重试的次数。",
        "rows_written": "任务已成功写入的数据行数。",
        "next_run_at": "任务下次允许执行的时间。",
        "lease_token": "当前执行者持有的任务租约标识。",
        "lease_until": "当前任务租约的到期时间。",
        "last_started_at": "任务最近一次开始执行的时间。",
        "completed_at": "任务最近一次结束执行的时间。",
        "last_success_at": "任务最近一次成功完成的时间。",
        "last_error": "任务最近一次失败的错误摘要。",
        "updated_at": "任务记录最近一次更新的时间。",
    },
    "market_community_trend": {
        "market": "社区热度名单所属市场代码。",
        "symbol": "社区热度名单中的证券系统代码。",
        "position": "证券在该市场热度名单中的排名位置。",
        "name": "来源提供的证券显示名称。",
        "logo_url": "证券标识图片的地址。",
        "fetched_at": "本系统获取该市场热度名单的时间。",
    },
    "market_breadth_snapshot": {
        "market": "该市场广度快照对应的市场代码。",
        "payload": "市场广度指标集合，以 JSON 格式保存。",
        "computed_at": "本系统最近一次成功计算该市场广度的时间。",
    },
    "fact_industry_daily": {
        "industry_id": "板块或行业分类节点主键。",
        "trade_date": "分类节点统计数据对应的交易日期。",
        "payload": "完整统计结果的 JSON 数据，用于保留扩展指标或兼容字段。",
        "computed_at": "本系统计算或写入该分类统计结果的时间。",
        "currency": "市值或成交金额使用的币种。",
        "volume_unit": "成交量使用的单位。",
        "market_cap": "该板块或行业成分证券的总市值。",
        "dividend_yield_percent": "该板块或行业的股息率百分数值。",
        "change_percent": "该板块或行业当日涨跌幅百分数值。",
        "volume": "该板块或行业成分证券的合计成交量。",
        "turnover": "该板块或行业成分证券的合计成交金额。",
        "member_count": "来源统计的板块或行业成分证券数量。",
        "matched_stock_count": "成功匹配到本地证券维度的成分证券数量。",
        "industry_count": "该板块下的行业数量；行业节点可为空。",
        "performance_1w_percent": "一周区间表现百分数值。",
        "performance_1m_percent": "一月区间表现百分数值。",
        "performance_3m_percent": "三个月区间表现百分数值。",
        "performance_6m_percent": "六个月区间表现百分数值。",
        "performance_ytd_percent": "本年年初至统计日的表现百分数值。",
        "performance_1y_percent": "一年区间表现百分数值。",
        "performance_5y_percent": "五年区间表现百分数值。",
        "performance_10y_percent": "十年区间表现百分数值。",
        "performance_all_percent": "自可用历史起始日至统计日的表现百分数值。",
        "data_as_of": "来源统计数据对应的时间。",
        "source_api": "分类统计数据来源接口标识。",
        "calculation_method": "统计指标的计算口径说明。",
    },
    "hist_instrument_industry": {
        "membership_history_id": "证券行业归属历史记录主键。",
        "instrument_id": "关联统一证券维度的证券主键。",
        "scheme_code": "历史归属所使用的分类方案代码。",
        "industry_id": "历史时期证券所属的行业分类节点主键。",
        "valid_from": "来源明确提供的归属生效日期。",
        "valid_to": "来源明确提供的归属失效日期；当前仍有效时为空。",
        "observed_at": "本系统采集或观察到这条历史归属的时间。",
        "source_api": "历史归属数据来源接口标识。",
        "source_record_id": "来源系统中的证券或归属记录标识。",
        "confidence": "来源或映射可信度，范围为 0 到 1。",
        "is_primary": "该历史归属是否为证券在此方案下的主要归属。",
    },
}


def _sql_literal(value: str) -> str:
    """将固定中文注释转换为 PostgreSQL 字符串字面量。"""
    return "'" + value.replace("'", "''") + "'"


def upgrade():
    """为数据库缺少说明的表和字段写入中文注释。"""
    for table_name, comment in TABLE_COMMENTS.items():
        op.execute(
            f'COMMENT ON TABLE public."{table_name}" IS {_sql_literal(comment)}'
        )
    for table_name, columns in COLUMN_COMMENTS.items():
        for column_name, comment in columns.items():
            op.execute(
                f'COMMENT ON COLUMN public."{table_name}"."{column_name}" '
                f'IS {_sql_literal(comment)}'
            )

    # 将统一证券维度中唯一的英文注释改为中文说明。
    op.execute(
        'COMMENT ON COLUMN public."dim_instrument"."security_kind" '
        f'IS {_sql_literal("证券细分类型，例如公司股票、ETF、杠杆基金、指数或未知类型。")}'
    )


def downgrade():
    """撤销本迁移新增的注释，并恢复原有英文证券类型注释。"""
    for table_name, columns in COLUMN_COMMENTS.items():
        for column_name in columns:
            op.execute(
                f'COMMENT ON COLUMN public."{table_name}"."{column_name}" IS NULL'
            )
    for table_name in TABLE_COMMENTS:
        op.execute(f'COMMENT ON TABLE public."{table_name}" IS NULL')
    op.execute(
        'COMMENT ON COLUMN public."dim_instrument"."security_kind" '
        "IS 'listed company, ETF, leveraged fund, index or unknown'"
    )

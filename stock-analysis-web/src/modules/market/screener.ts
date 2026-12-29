import type { ScreenerStock } from './screener-api'

// 列定义沿用原页面及后端字段口径，避免迁移时改变财务指标含义。
export type ScreenerColumn = [field: string, title: string, subtitle: string, kind: string]
export const CATEGORIES: Record<string, ScreenerColumn[]> = {
  overview: [
    ['TickerUniversal', '商品代码', '', 'text'], ['Price', '价格', '', 'price'],
    ['Change|TimeResolution1D', '涨跌 %', '1天', 'percent'], ['Volume|TimeResolution1D', '成交量', '1天', 'quantity'],
    ['RelativeVolume|TimeResolution1D', '相对成交量', '1天', 'ratio'], ['MarketCap', '总市值', '', 'money'],
    ['PriceToEarnings', 'P/E', '', 'ratio'], ['EpsDiluted|ttm', '摊薄每股收益', '净利率，TTM', 'currency'],
    ['EpsDilutedGrowth|YoYTTM', '每股收益缓慢增长', 'TTM同比', 'percent'],
    ['DividendsYield|ttm', '股息收益率 %', '净利率，TTM', 'percent'],
    ['Sector', '板块', '', 'text'], ['AnalystRating', '分析师评级', '', 'rating'],
  ],
  performance: [
    ['TickerUniversal', '商品代码', '', 'text'], ['Price', '价格', '', 'price'],
    ['Change|TimeResolution1D', '涨跌 %', '1天', 'percent'],
    ['Performance|Interval1W', '表现 %', '1周', 'percent'], ['Performance|Interval1M', '表现 %', '1月', 'percent'],
    ['Performance|Interval3M', '表现 %', '3月', 'percent'], ['Performance|Interval6M', '表现 %', '6月', 'percent'],
    ['Performance|IntervalYTD', '表现 %', 'YTD', 'percent'], ['Performance|Interval1Y', '表现 %', '1年', 'percent'],
    ['Performance|Interval5Y', '表现 %', '5年', 'percent'], ['Performance|Interval10Y', '表现 %', '10年', 'percent'],
    ['Performance|IntervalAll', '表现 %', '全部时间', 'percent'],
    ['Volatility|Interval1W', '波动率', '1周', 'percent'], ['Volatility|Interval1M', '波动率', '1月', 'percent'],
  ],
  technicals: [
    ['TickerUniversal', '商品代码', '', 'text'], ['TechnicalRating|TimeResolution1D', '技术评级', '1天', 'rating'],
    ['RatingMa|TimeResolution1D', 'MA评级', '1天', 'rating'], ['RatingOscillators|TimeResolution1D', 'Os评级', '1天', 'rating'],
    ['RelativeStrengthIndex|14|TimeResolution1D', 'RSI,14', '1天', 'number'],
    ['Momentum|10|TimeResolution1D', 'Mom,10', '1天', 'number'],
    ['AwesomeOscillator|TimeResolution1D', 'AO动量震荡指标', '1天', 'number'],
    ['CommodityChannelIndex|20|TimeResolution1D', 'CCI,20', '1天', 'number'],
    ['Stochastic|14,3,3|TimeResolution1D|Stochastic:K', 'Stoch,14,3,3 %K', '1天', 'number'],
    ['Stochastic|14,3,3|TimeResolution1D|Stochastic:D', 'Stoch,14,3,3 %D', '1天', 'number'],
    ['Macd|12,26|TimeResolution1D|Macd:Level', 'MACD,12,26 Level', '1天', 'number'],
    ['Macd|12,26|TimeResolution1D|Macd:Signal', 'MACD,12,26 Signal', '1天', 'number'],
  ],
  valuation: [
    ['TickerUniversal', '商品代码', '', 'text'], ['MarketCap', '总市值', '', 'money'],
    ['MarketCapPerf|Interval1Y', '市值表现 %', '1年', 'percent'], ['PriceToEarnings', 'P/E', '', 'ratio'],
    ['PriceToEarningsToGrowth|ttm', 'PEG', '净利率，TTM', 'ratio'], ['PriceToSales', '市销率', '', 'ratio'],
    ['PriceToBook', 'P/B', '', 'ratio'], ['PriceToCashFlow', 'P/CF', '', 'ratio'],
    ['PriceToFreeCashFlow', 'P/FCF', '', 'ratio'], ['PriceToCashRatio', '价格/现金', '', 'ratio'],
    ['Ev', '企业价值', '', 'money'], ['EvToRevenue|ttm', 'EV/收入', '净利率，TTM', 'ratio'],
    ['EvToEbit|ttm', 'EV/EBIT', '净利率，TTM', 'ratio'], ['EvToEbitda|ttm', 'EV/EBITDA', '净利率，TTM', 'ratio'],
  ],
  dividends: [
    ['TickerUniversal', '商品代码', '', 'text'], ['DividendsPerShare|fy', '每股股息', 'FY', 'currency'],
    ['DividendsPerShare|fq', '每股股息', 'FQ', 'currency'], ['DividendsYield|ttm', '股息收益率 %', '净利率，TTM', 'percent'],
    ['DividendsYieldForward', '股息收益率%（指示）', '', 'percent'], ['DividendPayoutRatio|ttm', '派息率 %', '净利率，TTM', 'percent'],
    ['DividendsPerShareGrowth|YoYAnnual', 'DPS增长 %', '年度同比', 'percent'],
    ['ContinuousDivPayout', '持续股息支付', '', 'number'], ['ContinuousDivGrowth', '持续股息增长', '', 'number'],
  ],
  profitability: [
    ['TickerUniversal', '商品代码', '', 'text'], ['GrossMargin|ttm', '毛利率', '净利率，TTM', 'percent'],
    ['OperatingMargin|ttm', 'Op保证金 %', '净利率，TTM', 'percent'], ['PreTaxMargin|ttm', '税前利润率', '净利率，TTM', 'percent'],
    ['NetMargin|ttm', '净利率 %', '净利率，TTM', 'percent'], ['FreeCashFlowMargin|ttm', '自由现金流保证金', '净利率，TTM', 'percent'],
    ['ReturnOnAssets|ttm', '资产收益率', '净利率，TTM', 'percent'], ['ReturnOnEquity|ttm', '净资产收益率', '净利率，TTM', 'percent'],
    ['ReturnOnInvestedCapital|ttm', 'ROIC', '净利率，TTM', 'percent'], ['ResearchNDevelopmentRatio|ttm', '研发比率', '净利率，TTM', 'percent'],
    ['SellingGeneralNAdminExpensesRatio|ttm', 'SG&A比率', '净利率，TTM', 'percent'],
  ],
  incomeStatement: [
    ['TickerUniversal', '商品代码', '', 'text'], ['RecentFiscalPeriod|current', '财务期间', '目前', 'period'],
    ['FiscalPeriodEndDate|current', '财务期末', '目前', 'period'], ['TotalRevenue|ttm', '收入', '净利率，TTM', 'money'],
    ['RevenueGrowth|YoYTTM', '收入增长', 'TTM同比', 'percent'], ['GrossProfit|ttm', '毛利润', '净利率，TTM', 'money'],
    ['OperatingIncome|ttm', '营业收入', '净利率，TTM', 'money'], ['NetIncome|ttm', '净收入', '净利率，TTM', 'money'],
    ['Ebitda|ttm', '税息折旧及摊销前利润(EBITDA)', '净利率，TTM', 'money'],
    ['EpsDiluted|ttm', '摊薄每股收益', '净利率，TTM', 'currency'], ['EpsDilutedGrowth|YoYTTM', '每股收益缓慢增长', 'TTM同比', 'percent'],
  ],
  balanceSheet: [
    ['TickerUniversal', '商品代码', '', 'text'], ['RecentFiscalPeriod|current', '财务期间', '目前', 'period'],
    ['FiscalPeriodEndDate|current', '财务期末', '目前', 'period'], ['TotalAssets|fq', '总资产', 'FQ', 'money'],
    ['TotalCurrentAssets|fq', '流动资产', 'FQ', 'money'], ['CashNShortTermInvest|fq', '手头现金', 'FQ', 'money'],
    ['TotalLiabilities|fq', '总负债', 'FQ', 'money'], ['TotalDebt|fq', '总债务', 'FQ', 'money'],
    ['NetDebt|fq', '净债务', 'FQ', 'money'], ['TotalEquity|fq', '权益总额', 'FQ', 'money'],
    ['CurrentRatio|fq', '流动比率', 'FQ', 'ratio'], ['QuickRatio|fq', '速动比率', 'FQ', 'ratio'],
    ['DebtToEquityRatio|fq', '债务/股权', 'FQ', 'ratio'], ['CashToDebt|fq', '现金/债务', 'FQ', 'ratio'],
  ],
  cashFlow: [
    ['TickerUniversal', '商品代码', '', 'text'], ['RecentFiscalPeriod|current', '财务期间', '目前', 'period'],
    ['FiscalPeriodEndDate|current', '财务期末', '目前', 'period'], ['CashFromOperating|ttm', '经营CF', '净利率，TTM', 'money'],
    ['CashFromInvesting|ttm', '投资CF', '净利率，TTM', 'money'], ['CashFromFinancing|ttm', '融资CF', '净利率，TTM', 'money'],
    ['FreeCashFlow|ttm', 'FCF', '净利率，TTM', 'money'], ['CapitalExpenditures|ttm', 'CapEx', '净利率，TTM', 'money'],
  ],
};

// 只对后端有稳定排序字段的列启用点击排序，避免空值列假装已经排序。
export const SORTABLE_FIELDS = new Set([
  'TickerUniversal', 'Price', 'Change|TimeResolution1D', 'Volume|TimeResolution1D',
  'MarketCap', 'PriceToEarnings', 'PriceToBook', 'PriceToSales', 'DividendsYield|ttm',
  'Sector', 'TotalAssets|fq',
]);
export const PAGE_SIZE = 100;
export const RANK_TITLES: Record<string, string> = {
  'all-stocks': '所有中国股票', gainers: '涨幅榜', losers: '最大输家', 'large-cap': '大盘股',
  'small-cap': '小盘股', 'largest-employers': '最大雇主', 'high-dividend': '高股息',
  'highest-net-income': '最高净收入', 'highest-cash': '最多现金',
  'highest-profit-per-employee': '员工人均利润最高', 'highest-revenue-per-employee': '员工人均收入最高',
  active: '最活跃', 'unusual-volume': '异常成交量', 'most-volatile': '最大波动', 'high-beta': '高贝塔',
  'best-performing': '表现最佳', 'highest-revenue': '最高收入', 'most-expensive': '最贵股',
  'penny-stocks': '低价股', overbought: '超买', oversold: '超卖', ath: '历史高点', atl: '历史低点',
  '52wk-high': '52周新高', '52wk-low': '52周新低',
};

// 通过服务端返回值读取行数据，未提供的数据留作空值显示。
export function fieldValue(item: ScreenerStock, field: string): string | number | null | undefined {
  if (field === 'TickerUniversal') return item.code;
  if (field === 'Price') return item.price;
  if (field === 'Change|TimeResolution1D') return item.change_percent;
  if (field === 'Volume|TimeResolution1D') return item.volume;
  if (field === 'MarketCap') return item.market_cap;
  if (field === 'PriceToEarnings') return item.pe_ttm;
  if (field === 'PriceToBook') return item.pb;
  if (field === 'PriceToSales') return item.ps_ttm;
  if (field === 'Sector') return item.sector;
  return item.metrics?.[field] ?? null;
}

// 使用页面原有紧凑单位格式展示规模数据。
function compactNumber(value: number, digits = 2) {
  const absolute = Math.abs(value);
  const scales: [number, string][] = [[1e12, 'T'], [1e9, 'B'], [1e6, 'M'], [1e3, 'K']];
  const [divisor, suffix] = scales.find(([threshold]) => absolute >= threshold) || [1, ''];
  const number = (value / divisor).toLocaleString('en-US', { maximumFractionDigits: digits });
  return `${number}${suffix}`;
}

// 按列的度量类型渲染百分数、比率、货币和数量。
export function formatValue(value: string | number | null | undefined, kind: string, item: ScreenerStock): { text: string; unit?: string; color?: boolean } {
  if (value === null || value === undefined || value === '' || value === '—') return { text: '—' };
  if (kind === 'text' || kind === 'period' || kind === 'rating') return { text: String(value) };
  const number = Number(value);
  if (!Number.isFinite(number)) return { text: String(value) };
  if (kind === 'percent') return { text: `${number > 0 ? '+' : ''}${number.toFixed(2)}%`, color: true };
  if (kind === 'price' || kind === 'currency') {
    return { text: number.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), unit: item.currency === 'CNY' ? '人民币' : item.currency };
  }
  if (kind === 'money') return { text: compactNumber(number), unit: item.currency === 'CNY' ? '人民币' : item.currency };
  if (kind === 'quantity') return { text: compactNumber(number, 2) };
  return { text: number.toLocaleString('en-US', { maximumFractionDigits: 2 }) };
}


// 榜单按钮与数据标签集中维护，桌面和窄屏共用同一份显示文案。
export const RANK_LABELS: Record<string, string> = {
  "all-stocks": "所有股票",
  "gainers": "涨幅榜",
  "losers": "最大输家",
  "large-cap": "大盘股",
  "small-cap": "小盘股",
  "largest-employers": "最大雇主",
  "high-dividend": "高股息",
  "highest-net-income": "最高净收入",
  "highest-cash": "最多现金",
  "highest-profit-per-employee": "员工人均利润最高",
  "highest-revenue-per-employee": "员工人均收入最高",
  "active": "最活跃",
  "unusual-volume": "异常成交量",
  "most-volatile": "最大波动",
  "high-beta": "高贝塔",
  "best-performing": "最佳表现",
  "highest-revenue": "最高收入",
  "most-expensive": "最昂贵",
  "penny-stocks": "低价股",
  "overbought": "超买",
  "oversold": "超卖",
  "ath": "历史高点",
  "atl": "历史低点",
  "52wk-high": "52周最高",
  "52wk-low": "52周最低"
}
export const CATEGORY_LABELS = {
  "overview": "概览",
  "performance": "表现",
  "technicals": "技术指标",
  "valuation": "估值",
  "dividends": "股利",
  "profitability": "盈利能力",
  "incomeStatement": "损益表",
  "balanceSheet": "资产负债表",
  "cashFlow": "现金流"
}

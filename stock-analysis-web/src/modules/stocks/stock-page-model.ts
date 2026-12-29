import type { FinancialPeriod, StockPageBundle } from './stock-page-api'

// 历史详情文档的公司证券链接转入原生路由，指数和其他品种继续交给各自业务。
export function legacyStockPage(symbol: unknown, tab: unknown): string | undefined {
  if (typeof symbol !== 'string') return
  const slug = symbol.replace(':','-').toUpperCase()
  if (!/^(SSE-6\d{5}|SZSE-[03]\d{5}|BSE-\d{6}|HKEX-\d{1,5})$/.test(slug) || slug.startsWith('SZSE-399')) return
  const requested = typeof tab === 'string' ? tab.replace(/^\/+|\/+$/g,'').toLowerCase() : ''
  const suffix = (requested.startsWith('financials-') || ['documents','news','technicals','forecast-price-target','seasonals'].includes(requested)) ? requested + '/' : ''
  return `/symbols/${slug}/${suffix}`
}

// 缺失值与零值严格区分，避免空行情在迁移过程中显示为 0。
export function stockNumber(value: unknown, digits = 2): string { return value !== null && value !== undefined && value !== '' && Number.isFinite(Number(value)) ? Number(value).toLocaleString('zh-CN', { minimumFractionDigits: digits, maximumFractionDigits: digits }) : '—' }
export function stockAmount(value: unknown): string { if (value == null || value === '' || !Number.isFinite(Number(value))) return '—'; const n = Number(value); return Math.abs(n) >= 1e12 ? stockNumber(n / 1e12) + ' 万亿' : Math.abs(n) >= 1e8 ? stockNumber(n / 1e8) + ' 亿' : Math.abs(n) >= 1e4 ? stockNumber(n / 1e4) + ' 万' : stockNumber(n) }
export function financialPeriods(periods: FinancialPeriod[], annual: boolean): FinancialPeriod[] {
  const sorted = [...periods].sort((a,b) => a.period.localeCompare(b.period))
  if (annual) return sorted.filter(row => row.period.endsWith('12-31') && !row.cumulative_ytd).slice(-8)
  // 累计利润表按相邻季度差分；资产负债表是时点数，不参与差分。
  return sorted.filter(row => row.cumulative_ytd).map(row => {
    const quarter = Number(row.period.slice(5,7)) / 3
    const previous = sorted.find(p => p.cumulative_ytd && p.period.slice(0,4) === row.period.slice(0,4) && Number(p.period.slice(5,7)) === (quarter - 1) * 3)
    const metrics: FinancialPeriod['metrics'] = {}
    for (const field of ['revenue','net_profit','eps_basic','cost_of_revenue','operating_cash_flow']) {
      const value = row.metrics[field]?.value, prior = previous?.metrics[field]?.value
      if (value != null && (quarter === 1 || prior != null)) metrics[field] = { ...row.metrics[field], value: value - (quarter === 1 ? 0 : prior!) }
    }
    const revenue = metrics.revenue?.value, profit = metrics.net_profit?.value, cost = metrics.cost_of_revenue?.value
    if (revenue != null && revenue !== 0) {
      if (profit != null) metrics.net_margin_percent = { value: profit / revenue * 100, unit: 'percent' }
      if (cost != null) metrics.gross_margin_percent = { value: (revenue - cost) / revenue * 100, unit: 'percent' }
    }
    return { ...row, metrics }
  }).filter(row => Object.keys(row.metrics).length).slice(-8)
}
export function stockFacts(bundle: StockPageBundle): [string, string][] {
  const values = bundle.fundamentals.valuation, profile = bundle.fundamentals.profile
  const eps = bundle.fundamentals.metrics?.find(metric => metric.code === 'eps_basic')?.value
  const annual=bundle.reports.find(row=>row.report.report_period.endsWith('12-31'))
  return [['市值', stockAmount(values?.market_cap)], ['股息收益率', values?.dividend_yield_percent == null ? '—' : stockNumber(values.dividend_yield_percent) + '%'], ['市盈率 (TTM)', stockNumber(values?.pe_ttm)], ['基本每股收益', stockNumber(eps)], ['净收入（FY）',stockAmount(annual?.metrics.net_profit?.value)],['收入（FY）',stockAmount(annual?.metrics.revenue?.value)],['流通股',stockAmount(values?.float_shares)],['Beta（1年）',stockNumber(bundle.beta)],['创立', profile?.founded_on || '—']]
}

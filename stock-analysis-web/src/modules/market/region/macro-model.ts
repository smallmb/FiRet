import { localCodes } from '../../economy/indicator-codes'
import type { MacroSeries } from '../site/market-site-api'

export const countryPath = '/markets/world-economy/countries/china/'
export const groups = [
  ['国内生产总值', 'gdp', ['gdp_annual','gdp','gni_annual','gdp_per_capita','gdp_yoy','gdp_nominal_yoy']],
  ['政府部门', 'gov', ['gov_revenue','gov_budget_spending','gov_budget_revenue','gov_budget_balance','central_debt_balance','central_debt_gdp']],
  ['价格', 'prce', ['cpi_mom','cpi_yoy','ppi_yoy','cpi_index']],
  ['劳动', 'lbr', ['employment','registered_unemployment','registered_unemployment_rate','unemployment','average_wage']],
] as const

// 只跳转至已有且口径一致的指标，未映射的序列保留分类入口。
export function indicatorPath(code: string) {
  const symbol = Object.keys(localCodes).find(key => localCodes[key] === code)
  const group = groups.find(([, , codes]) => codes.some(item => item === code))
  return symbol ? '/symbols/ECONOMICS-' + symbol + '/' : countryPath + (group ? '?category=' + group[1] : '')
}

// 以最新有效报告期为锚点，保留区间起点。后发布的同日修订值覆盖旧值。
export function historyPoints(row: MacroSeries, years = 0) {
  const byDate = new Map<string, MacroSeries['points'][number]>()
  for (const point of row.points) {
    const day = point.period_end
    if (!Number.isFinite(point.value) || !/^\d{4}-\d\d-\d\d$/.test(day) || !Number.isFinite(Date.parse(day))) continue
    if (new Date(day).toISOString().slice(0,10) === day) byDate.set(day, point)
  }
  const dates = Array.from(byDate.keys()).sort()
  const latest = dates.at(-1)
  if (!latest) return []
  const start = new Date(latest)
  const month = start.getUTCMonth()
  start.setUTCFullYear(start.getUTCFullYear() - years)
  if (month !== start.getUTCMonth()) start.setUTCDate(0)
  const cutoff = start.toISOString().slice(0,10)
  return dates.filter(date => !years || date >= cutoff).map(date => byDate.get(date)!)
}

// 仅公布日序列能构成财经事件，普通指标的期末日期不代表发布日期。
export function recentReleases(rows: MacroSeries[]) {
  return rows.filter(row => row.frequency === 'release').flatMap(row => {
    const points = historyPoints(row).slice(-13)
    return points.map((point, index) => ({ row, point, previous: points[index - 1] })).slice(-12)
  }).sort((a,b) => b.point.period_end.localeCompare(a.point.period_end)).slice(0,12)
}

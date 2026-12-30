import type { MarketGroup } from './market-site-api'
import type { Region } from '../region/api'

// 目录提供导航编号与顺序，收益统一取同一个行情快照。
export type Sector = Omit<MarketGroup, 'sector_id'> & { sector_id?: string | number }
export function sectorRows(groups: Sector[], directory: MarketGroup[]): Sector[] {
  const order = new Map(directory.map((g, i) => [g.name, { id: g.sector_id, i }]))
  return groups.filter(g => g.stock_count > 0).map(g => ({
    ...g, sector_id: order.get(g.name)?.id,
  })).sort((a,b) => (order.get(a.name)?.i ?? Infinity) - (order.get(b.name)?.i ?? Infinity)
    || b.stock_count - a.stock_count)
}
export const periods = [
  ['change_percent','今天'], ['return_1w','1周'], ['return_1m','1个月'], ['return_6m','6个月'],
  ['return_ytd','今年开年至现在'], ['return_1y','1年'], ['return_5y','5年'], ['return_10y','10年'],
] as const
export function monthlyLeaders(rows: Sector[]) {
  const valid = rows.filter(row => Number.isFinite(row.return_1m))
  // 对齐主流市场概览口径：优先取总市值排名前 7 的核心板块，再按近 1 个月涨跌幅由高到低展示。
  const hasMarketCap = valid.some(row => typeof row.market_cap === 'number' && row.market_cap > 0)
  const pool = hasMarketCap
    ? [...valid].sort((a, b) => (b.market_cap ?? 0) - (a.market_cap ?? 0)).slice(0, 7)
    : valid
  return [...pool].sort((a, b) => b.return_1m! - a.return_1m!).slice(0, 7)
}

// 香港榜单使用支持地区参数的分析目录，避免误入仅有 A 股的筛选器。
export const rankings = [
  ['unusual', '异常成交量', 'unusual-volume', '查看所有成交量异常的股票'],
  ['volatile', '最大波动', 'most-volatile', '查看价格变化最大的所有股票'],
  ['gainers', '涨幅榜', 'gainers', '查看每日涨幅最大的所有股票'],
  ['losers', '跌幅榜', 'losers', '查看每日跌幅最大的所有股票'],
] as const
export function rankPath(market: Region, rank: string) {
  if (market === 'HKEX') {
    const key = rankings.find(row => row[2] === rank)?.[0] ?? 'active'
    return { path: '/markets/stocks-china/market-movers-active/', query: { market, rank: key } }
  }
  return { path: '/markets/stocks-china/market-movers-' + rank + '/' }
}
export function sectorPath(id?: string | number) {
  return { path: '/markets/stocks-china/sectorandindustry-sector/', query: id ? { sector_id: id } : {} }
}

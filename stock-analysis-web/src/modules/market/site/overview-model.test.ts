import { describe, expect, it } from 'vitest'
import { monthlyLeaders, rankPath, sectorRows, type Sector } from './overview-model'

// 同名板块的旧目录只用于导航，涨跌数据不可覆盖分析快照。
const sample = (name: string, value: number | null): Sector => ({
  name, stock_count: 10, market_cap: null, dividend_yield_percent: null,
  change_percent: null, volume: null, return_1m: value,
})
describe('股票概览数据口径', () => {
  it('按目录顺序展示，保留最新值以及未匹配的板块', () => {
    const rows = sectorRows([sample('运输',1), sample('财务',0)], [{ ...sample('财务',-9), sector_id:'14' }])
    expect(rows.map(r => [r.name,r.sector_id,r.return_1m])).toEqual([['财务','14',0],['运输',undefined,1]])
  })
  it('剔除缺失值和无成分板块，合法零值排在负值之前', () => {
    const rows = sectorRows([sample('甲',-1), sample('乙',null), sample('丙',0), {...sample('丁',5),stock_count:0}],[])
    expect(monthlyLeaders(rows).map(r => r.name)).toEqual(['丙','甲'])
    expect(rows.map(r => r.name)).toEqual(['甲','乙','丙'])
  })
  it('榜单跳转保留地区及对应的排名口径', () => {
    expect(rankPath('HKEX','unusual-volume')).toEqual({path:'/markets/stocks-china/market-movers-active/',query:{market:'HKEX',rank:'unusual'}})
    expect(rankPath('CN','most-volatile').path).toBe('/markets/stocks-china/market-movers-most-volatile/')
  })
})

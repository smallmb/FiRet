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
  it('有总市值时优先取总市值前 7 大板块，再按 1 个月收益降序排列', () => {
    const withCap = (name: string, cap: number, ret: number): Sector => ({
      ...sample(name, ret), market_cap: cap,
    })
    const rows = [
      withCap('小板块', 1e11, 20),
      withCap('财务', 22e12, 0.39),
      withCap('电子科技', 20e12, -8.85),
      withCap('制造业', 15e12, -1.21),
      withCap('加工制造业', 7e12, -0.44),
      withCap('能源矿产', 6e12, 5.48),
      withCap('健康科技', 5.5e12, -0.95),
      withCap('非能源矿业', 4.7e12, -0.78),
    ]
    expect(monthlyLeaders(rows).map(r => r.name)).toEqual([
      '能源矿产', '财务', '加工制造业', '非能源矿业', '健康科技', '制造业', '电子科技',
    ])
  })
  it('榜单跳转保留地区及对应的排名口径', () => {
    expect(rankPath('HKEX','unusual-volume')).toEqual({path:'/markets/stocks-china/market-movers-active/',query:{market:'HKEX',rank:'unusual'}})
    expect(rankPath('CN','most-volatile').path).toBe('/markets/stocks-china/market-movers-most-volatile/')
  })
})

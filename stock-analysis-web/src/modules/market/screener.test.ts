import { describe, expect, it } from 'vitest'
import { CATEGORIES, fieldValue, formatValue } from './screener'
import type { ScreenerStock } from './screener-api'

// 覆盖迁移中最易改变口径的空值、零值、百分数和规模单位。
const stock: ScreenerStock = {
  symbol: 'SZSE:000001', code: '000001', name: '平安银行', currency: 'CNY', price: 12.23,
  change_percent: -1.77, volume: 212240800, market_cap: 225884887824.72,
  pe_ttm: 5.195, pb: 0.474, ps_ttm: 1.687, sector: '财务',
  metrics: { 'DividendsYield|ttm': 4.98 },
}

describe('股票列表迁移的数据展示口径', () => {
  it('九类列集合均保留代码列，缺少指标时不推算结果', () => {
    expect(Object.keys(CATEGORIES)).toHaveLength(9)
    for (const columns of Object.values(CATEGORIES)) expect(columns[0]?.[0]).toBe('TickerUniversal')
    expect(fieldValue(stock, 'Price')).toBe(12.23)
    expect(fieldValue(stock, 'DividendsYield|ttm')).toBe(4.98)
    expect(fieldValue(stock, 'RelativeStrengthIndex|14|TimeResolution1D')).toBeNull()
  })

  it('区分无值和零，保持中文紧凑规模与无符号比率口径', () => {
    expect(formatValue(null, 'percent', stock).text).toBe('—')
    expect(formatValue(0, 'percent', stock).text).toBe('0.00%')
    expect(formatValue(-1.77, 'percent', stock).text).toBe('-1.77%')
    expect(formatValue(4.98, 'percent', stock).text).toBe('+4.98%')
    expect(formatValue(4.98, 'rate', stock)).toEqual({ text: '4.98%' })
    expect(formatValue(stock.price, 'price', stock)).toEqual({ text: '12.23' })
    expect(formatValue(stock.market_cap, 'money', stock)).toEqual({ text: '2,258.85亿' })
    expect(formatValue(stock.volume, 'quantity', stock).text).toBe('2.12亿')
  })
})

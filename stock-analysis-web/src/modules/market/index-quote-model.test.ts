import { expect, it } from 'vitest'
import { indexMetric, quoteSortValue, sortIndexRows, type IndexQuoteRow } from './index-quote-model'
import { isForeignIndex, isRemovedIndexRoute } from './index-scope'
import { isRegionalIndex } from './index-quote-api'

it('数值排序正确识别千分位、负号、评级，缺失值不变成零', () => {
  expect(quoteSortValue('−1,234.50')).toBe(-1234.5)
  expect(quoteSortValue('强烈卖出')).toBe(-2)
  expect(quoteSortValue('0.00%')).toBe(0)
  expect(quoteSortValue('—')).toBeNull()
  const rows = [{ symbol: 'a' }, { symbol: 'b' }, { symbol: 'c' }] as IndexQuoteRow[]
  const values: Record<string, number | null> = { a: null, b: 0, c: 3 }
  expect(sortIndexRows(rows, row => values[row.symbol]!, true).map(row => row.symbol)).toEqual(['b', 'c', 'a'])
  expect(sortIndexRows(rows, row => values[row.symbol]!, false).map(row => row.symbol)).toEqual(['c', 'b', 'a'])
})

it('指标保持原有评级阈值、零值与百分比精度', () => {
  expect(indexMetric(null, 'RSI', 'technicals').text).toBe('—')
  expect(indexMetric(0, 'Perf.Y', 'performance').text).toBe('0.00%')
  expect(indexMetric(.51, 'Recommend.All', 'technicals')).toEqual({ text: '强烈买入', tone: 'positive' })
  expect(indexMetric(-.5, 'Recommend.All', 'technicals').text).toBe('卖出')
})

it('大陆与香港接口不会夹带提供商归入香港命名空间的海外指数', () => {
  expect(isRegionalIndex({ symbol: 'CSI:930050', name: '中证A50指数' }, 'CN')).toBe(false)
  expect(isRemovedIndexRoute('/symbols/CSI-930050/')).toBe(true)
  expect(isRemovedIndexRoute('/chart/', { symbol: 'CSI:930050' })).toBe(true)
  expect(isRegionalIndex({ symbol: 'HKEX:HSI', name: '恒生指数' }, 'HKEX')).toBe(true)
  expect(isRegionalIndex({ symbol: 'HKEX:CES100', name: '中华港股通精选100指数' }, 'HKEX')).toBe(true)
  expect(isRegionalIndex({ symbol: 'HKEX:DJI', name: '道琼斯工业平均指数' }, 'HKEX')).toBe(false)
  expect(isRegionalIndex({ symbol: 'NASDAQ:NDX', name: '纳斯达克100' }, 'CN')).toBe(false)
  // BSE 同时可能指孟买交易所，不能将其 SENSEX 当作北交所指数。
  expect(isRegionalIndex({ symbol: 'BSE:SENSEX', name: '印度SENSEX指数' }, 'CN')).toBe(false)
})

it('外国指数旧地址进入404，指数过滤不误判其他品种', () => {
  expect(isRemovedIndexRoute('/markets/indices/quotes-europe/')).toBe(true)
  expect(isRemovedIndexRoute('/symbols/NASDAQ-NDX/')).toBe(true)
  expect(isRemovedIndexRoute('/symbols/BSE-SENSEX/')).toBe(true)
  expect(isRemovedIndexRoute('/symbols/SSE-000001/', { view: 'index', index_symbol: 'SP:SPX' })).toBe(true)
  for (const value of ['NASDAQ-AAPL', 'NYSE-BA', 'EURUSD', 'TVC-US10Y', 'SSE-000001', 'HKEX-HSI']) expect(isForeignIndex(value), value).toBe(false)
  for (const path of ['/markets/indices/quotes-cn/', '/markets/indices/quotes-hk/', '/markets/indices/quotes-major/']) expect(isRemovedIndexRoute(path), path).toBe(false)
})

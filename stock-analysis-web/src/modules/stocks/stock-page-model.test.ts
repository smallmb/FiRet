import { expect,it } from 'vitest'
import { financialPeriods,legacyStockPage,stockAmount,stockNumber } from './stock-page-model'

it('历史公司证券地址保留页签，指数不进入公司股票视图',()=>{
  expect(legacyStockPage('sse:600036','news')).toBe('/symbols/SSE-600036/news/')
  expect(legacyStockPage('SZSE-300750','/financials-overview/')).toBe('/symbols/SZSE-300750/financials-overview/')
  expect(legacyStockPage('SZSE:399106','')).toBeUndefined()
  expect(legacyStockPage('SSE:000001','')).toBeUndefined()
})

it('行情缺失不转换为零，金额保留正负号和单位',()=>{
  expect(stockNumber(null)).toBe('—')
  expect(stockNumber(undefined)).toBe('—')
  expect(stockNumber(0)).toBe('0.00')
  expect(stockAmount(-120_000_000)).toBe('-1.20 亿')
})

it('累计财报按相邻季度差分，缺失季度不生成单季利润',()=>{
  const rows=financialPeriods([
    {period:'2025-03-31',cumulative_ytd:true,metrics:{revenue:{value:100},net_profit:{value:10},total_assets:{value:900}}},
    {period:'2025-06-30',cumulative_ytd:true,metrics:{revenue:{value:260},net_profit:{value:38},total_assets:{value:950}}},
    {period:'2025-12-31',cumulative_ytd:true,metrics:{revenue:{value:700}}},
  ],false)
  expect(rows.map(row=>row.metrics.revenue?.value)).toEqual([100,160])
  expect(rows[1]!.metrics.total_assets).toBeUndefined()
  expect(rows[1]!.metrics.net_margin_percent?.value).toBe(17.5)
})

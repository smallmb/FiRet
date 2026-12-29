import { expect, it } from 'vitest'
import { isCommoditySpot, isCryptoInstrument, isForexInstrument, isFuturesInstrument, isRemovedMarketRoute } from './removed-markets'

it('关闭加密货币市场、品种、新闻分类与图表入口', () => {
  for (const path of ['/markets/cryptocurrencies/', '/markets/cryptocurrencies/prices-all/', '/symbols/BTCUSD/etfs/', '/symbols/BINANCE-BTCUSDT/', '/news/markets/crypto/', '/crypto-coins-screener/']) {
    expect(isRemovedMarketRoute(path), path).toBe(true)
  }
  expect(isRemovedMarketRoute('/chart/', { symbol: 'BITSTAMP:BTCUSD' })).toBe(true)
  expect(isCryptoInstrument('ETHBTC')).toBe(true)
})

it('保留股票、基金和与币种重名的上市公司', () => {
  for (const symbol of ['SSE-600036', 'NASDAQ-COIN', 'NYSE-ETH', 'NASDAQ-IBIT', 'EURUSD', 'XAUUSD']) expect(isCryptoInstrument(symbol), symbol).toBe(false)
  expect(isRemovedMarketRoute('/chart/', { symbol: 'SZSE:002594' })).toBe(false)
})

it('停用外汇市场、新闻分类、货币对和图表入口', () => {
  for (const path of ['/markets/currencies/', '/markets/currencies/rates-major/index.html',
    '/markets/currencies/news/', '/news/markets/forex/', '/symbols/EURUSD/', '/symbols/FX_IDC-USDCNY/']) {
    expect(isRemovedMarketRoute(path), path).toBe(true)
  }
  expect(isRemovedMarketRoute('/chart/', { symbol: 'OANDA:EURUSD' })).toBe(true)
  expect(isRemovedMarketRoute('/symbols/USDCNY/', { exchange: 'FX_IDC' })).toBe(true)
  for (const symbol of ['NASDAQ:EURUSD', 'SSE-600036', 'XAUUSD', 'COMEX-GC1!']) {
    expect(isForexInstrument(symbol), symbol).toBe(false)
  }
  expect(isForexInstrument('GBPUSD')).toBe(true)
  for (const path of ['/markets/futures/', '/markets/futures/quotes-energy/', '/markets/futures/news/',
    '/news/markets/futures/', '/symbols/COMEX-GC1!/', '/symbols/SHFE-AU1!/']) {
    expect(isRemovedMarketRoute(path), path).toBe(true)
  }
  expect(isRemovedMarketRoute('/chart/', { symbol: 'CME_MINI:ES1!' })).toBe(true)
  expect(isFuturesInstrument('NASDAQ:MSFT')).toBe(false)
  expect(isCommoditySpot('XAUUSD')).toBe(true)
  expect(isRemovedMarketRoute('/symbols/XAUUSD/')).toBe(true)
  expect(isRemovedMarketRoute('/markets/indices/')).toBe(false)
})

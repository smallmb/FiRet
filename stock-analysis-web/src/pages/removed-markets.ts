// 停用的市场入口统一进入内容不可用页，交易所证券按独立身份保留。
const stockExchanges = new Set(['SSE', 'SZSE', 'BSE', 'HKEX', 'NASDAQ', 'NYSE', 'AMEX', 'LSE', 'XETR'])
const cryptoExchanges = /^(?:CRYPTO|CRYPTOCAP|BINANCE|BITSTAMP|COINBASE|KRAKEN|BYBIT|OKX|OKCOIN|GEMINI|KUCOIN|BITFINEX|BITGET|HTX)[-:]/i
const cryptoSymbols = /^(?:(?:BTC|ETH|XRP|SOL|ZEC|LTC|BCH|ADA|DOGE|DOT|BNB|USDT|USDC|TRX|AVAX|LINK|XMR|SHIB|PEPE|TON|SUI|CAP7|CHIPUS|EDGEX|GEODN|GOMINING|GRASS2|HYPE|JASMY|KAIA|LEO|TAGG|VVV)(?:(?:USD[TC]?|BTC|ETH)|\d+!?)?(?:\.D)?|TOTAL\d*)$/i
const currencies = new Set(['USD','CNY','EUR','JPY','GBP','AUD','NZD','CAD','CHF','HKD','SGD','KRW','INR','RUB','BRL','ZAR','MXN','TRY','SEK','NOK','DKK','PLN','TWD','THB','IDR','MYR','PHP','AED','SAR'])
const futuresExchange = /^(?:CME|CME_MINI|CBOT|NYMEX|COMEX|ICE|ICEEUR|ICEUS|SHFE|DCE|CZCE|CFFEX|INE|GFEX)[-:]/i

export function isForexInstrument(value: unknown): boolean {
  if (typeof value !== 'string') return false
  let symbol = value.trim().toUpperCase()
  try { symbol = decodeURIComponent(symbol) } catch { return false }
  if (/^(?:OANDA|FX_IDC|FX|FOREX)[-:]/.test(symbol)) return true
  // 已指定交易所的股票和指数不按六位字母误判为货币对。
  if (/^[A-Z_]+[-:]/.test(symbol)) return false
  return /^[A-Z]{6}$/.test(symbol) && symbol.slice(0, 3) !== symbol.slice(3) &&
    currencies.has(symbol.slice(0, 3)) && currencies.has(symbol.slice(3))
}

export function isFuturesInstrument(value: unknown): boolean {
  if (typeof value !== 'string') return false
  let symbol = value.trim().toUpperCase()
  try { symbol = decodeURIComponent(symbol) } catch { return false }
  return futuresExchange.test(symbol) || /^[A-Z0-9_]+\d!$/.test(symbol)
}

export function isCommoditySpot(value: unknown): boolean {
  if (typeof value !== 'string') return false
  let symbol = value.trim().toUpperCase()
  try { symbol = decodeURIComponent(symbol) } catch { return false }
  return /^(?:(?:TVC|OANDA|FX_IDC)[-:])?(?:XAU|XAG|XPT|XPD)(?:USD|CNY|EUR)$/.test(symbol)
}

export function isCryptoInstrument(value: unknown): boolean {
  if (typeof value !== 'string') return false
  let symbol = value.toUpperCase().trim()
  try { symbol = decodeURIComponent(symbol) } catch { return false }
  if (cryptoExchanges.test(symbol)) return true
  const exchange = symbol.split(/[-:]/)[0] || ''
  if (stockExchanges.has(exchange)) return false
  if (/^[A-Z_]+[-:]/.test(symbol)) symbol = symbol.replace(/^[A-Z_]+[-:]/, '')
  return cryptoSymbols.test(symbol.replaceAll('-', ''))
}

export function isRemovedMarketRoute(path: string, query: Record<string, unknown> = {}): boolean {
  if (/^\/markets\/(?:currencies|futures)(?:\/|$)|^\/news\/markets\/(?:forex|currencies|futures)(?:\/|$)/i.test(path)) return true
  if (/^\/(?:markets\/cryptocurrencies(?:\/|$)|crypto(?:-coins)?-(?:screener|heatmap)(?:\/|$)|(?:cex|dex)-screener(?:\/|$)|news\/markets\/(?:crypto|cryptocurrencies)(?:\/|$))/i.test(path)) return true
  const symbol = path.match(/^\/symbols\/([^/]+)/i)?.[1]
  if (symbol && (isCryptoInstrument(symbol) || isForexInstrument(symbol) || isFuturesInstrument(symbol) || isCommoditySpot(symbol))) return true
  if (symbol && /^(?:FX_IDC|OANDA|FOREX)$/i.test(String(query.exchange || ''))) return true
  const requested = Array.isArray(query.symbol) ? query.symbol[0] : query.symbol
  return /^\/chart(?:\/|$)/.test(path) &&
    (isCryptoInstrument(requested) || isForexInstrument(requested) || isFuturesInstrument(requested) || isCommoditySpot(requested))
}

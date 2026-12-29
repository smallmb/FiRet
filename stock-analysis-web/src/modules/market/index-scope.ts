// 指数业务仅提供大陆和香港，股票和债券按各自身份处理。
const foreignIndices = new Set(['BSE:SENSEX', 'SPX', 'NDX', 'IXIC', 'DJI', 'VIX', 'DXY', 'NI225', 'N225', 'UKX', 'DAX', 'PX1', 'XJO', 'TASI', 'J200', 'SP:SPX', 'NASDAQ:NDX', 'NASDAQ:IXIC', 'DJ:DJI', 'CBOE:VIX', 'TVC:DXY', 'TVC:NI225', 'FTSE:UKX', 'XETR:DAX', 'EURONEXT:PX1', 'SP:XJO', 'SP:S5COND', 'JSE:J200', 'TADAWUL:TASI'])
export function isForeignIndex(value: string): boolean { return foreignIndices.has(value.replace('-', ':').toUpperCase()) }
// 已下线的本地指数仍可能存在于旧收藏或外部链接中。
export function isRemovedIndex(value: string): boolean {
  return value.replace('-', ':').toUpperCase() === 'CSI:930050' || isForeignIndex(value)
}

export function isRemovedIndexRoute(path: string, query: Record<string, unknown> = {}): boolean {
  const group = path.match(/^\/markets\/indices\/quotes-([^/]+)/)?.[1]
  if (group && !['cn', 'hk', 'major', 'all'].includes(group)) return true
  const symbol = path.match(/^\/symbols\/([^/]+)/)?.[1]
  if (symbol) { try { if (isRemovedIndex(decodeURIComponent(symbol))) return true } catch { return false } }
  if (typeof query.index_symbol === 'string' && isRemovedIndex(query.index_symbol)) return true
  if (query.view === 'index' && typeof query.index_symbol === 'string' && !/^(?:SSE|SZSE|CSI|CNI|BSE|HKEX):/.test(query.index_symbol)) return true
  return (path.startsWith('/chart') || path === '/symbol-detail.html') && typeof query.symbol === 'string' && isRemovedIndex(query.symbol)
}

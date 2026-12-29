// 指数判断先于证券代码判断，尤其是深证指数与以 3 开头的创业板。
export function detailIdentity(slug: string, query: Record<string, unknown>) {
  const base = slug.toUpperCase().replace('-', ':')
  const requested = String(query.index_symbol || base).toUpperCase().replace('-', ':')
  const index = /^(SSE:0\d{5}|SZSE:399\d{3}|CSI:.+|CNI:.+|HKEX:H[A-Z0-9.]+)$/.test(base)
  if ((index || query.view === 'index') && /^(SSE|SZSE|CSI|CNI|BSE|HKEX):[A-Z0-9.]+$/.test(requested)) {
    return {kind:'index', symbol:requested}
  }
  const stock = String(query.stock_symbol || base).replace('-', ':').toUpperCase()
  if (/^(SSE:6\d{5}|SZSE:(?:0|3)\d{5}|BSE:\d{6}|HKEX:\d{1,5})$/.test(stock)) {
    return {kind:'stock',symbol:stock.replace(/^HKEX:(\d+)$/, (_,v:string) => 'HKEX:' + v.padStart(5,'0'))}
  }
  return {kind:'other',symbol:base}
}

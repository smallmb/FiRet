import type { RouteLocationNormalizedLoaded } from 'vue-router'

// 同源旧哈希链接也交给当前路由处理，避免形成双重哈希或刷新整个应用。
export function normalizePageLink(address: URL): URL {
  return address.pathname === '/' && address.hash.startsWith('#/')
    ? new URL(address.hash.slice(1), address.origin) : address
}

// 统一解析旧模板地址；浏览器仍显示用户原本访问的业务路径。
export function resolvePageUrl(route: RouteLocationNormalizedLoaded, knownRoutes: Set<string>): string {
  const pathname = route.path.endsWith('/') ? route.path : `${route.path}/`
  const known = knownRoutes.has(route.path) || knownRoutes.has(pathname)
  const stockScreenerRoute = pathname.match(/^\/markets\/stocks-china\/market-movers-([a-z0-9-]+)\/$/i)
  if (stockScreenerRoute && stockScreenerRoute[1] !== 'active') {
    // 榜单入口复用所有股票模板时，优先保留查询参数中的实际榜单。
    const rank = stockScreenerRoute[1] === 'all-stocks' && typeof route.query.screener_rank === 'string'
      ? route.query.screener_rank
      : stockScreenerRoute[1]
    const params = rank === 'all-stocks' ? '' : `?${new URLSearchParams({ screener_rank: rank }).toString()}`
    return `/markets/stocks-china/market-movers-all-stocks/${params}`
  }
  if (!known && route.path !== '/') return '/404.html'
  if (route.path === '/') return '/snapshot-home.html'
  const normalized = knownRoutes.has(route.path) ? route.path : pathname
  return `${normalized}${route.fullPath.slice(route.path.length)}`
}

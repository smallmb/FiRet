import { describe, expect, it } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { newsRoutes } from './news-routes'
import { isDomesticNewsSymbol, newsDate } from './reader-model'
import { isNewsPayload, isVisibleMarketNews, newsMarketCategory } from './news-rules'

// 直接解析业务入口，避免新闻流再次落回旧模板。
describe('新闻路由和展示口径', () => {
  const router = createRouter({ history: createMemoryHistory(), routes: newsRoutes })
  it('新闻行情入口只保留沪深北和港股', () => {
    expect(['SSE:601398', 'SZSE:002594', 'BSE:920001', 'HKEX:00700'].every(isDomesticNewsSymbol)).toBe(true)
    expect(['NYSE:IBM', 'NASDAQ:AAPL', 'FX:USDCNY', 'TVC:CN10Y'].some(isDomesticNewsSymbol)).toBe(false)
  })
  it('保留历史收藏与分类地址', () => {
    expect(router.resolve('/news-flow/index.html?article=rss-89').name).toBe('news-flow')
    expect(router.resolve('/markets/currencies/news/').name).toBeUndefined()
    expect(router.resolve('/markets/futures/news/index.html').name).toBeUndefined()
    expect(router.resolve('/news/markets/stocks/').params.value).toBe('stocks')
    expect(router.resolve('/news/top-providers/财联社快讯/').name).toBe('news-overview')
  })
  it('日期精度的公告跨时区后不显示虚构的时分', () => {
    const label = newsDate('2026-12-10T16:00:00Z', true, true)
    expect(label).toContain('11')
    expect(label).not.toContain(':')
  })
  it('允许数据库末页为空且拒绝历史样本回退', () => {
    expect(isNewsPayload({ source: 'postgresql', items: [], has_more: false })).toBe(true)
    expect(isNewsPayload({ source: 'local_snapshot', items: [], as_of: '2026-12-01' })).toBe(false)
  })
  it('区分市场主题与地域范围', () => {
    const row = { symbols: [], summary: null, market: 'both' }
    expect(newsMarketCategory({ ...row, title: '恒生指数收盘' })).toBe('index')
    expect(newsMarketCategory({ ...row, title: '离岸人民币汇率' })).toBe('forex')
  })
  it('隐藏停用市场新闻并保留关联股票的综合报道', () => {
    const row = { symbols: [], summary: null, market: '' }
    expect(isVisibleMarketNews({ ...row, title: '黄金期货主力合约' })).toBe(false)
    expect(isVisibleMarketNews({ ...row, title: '离岸人民币汇率' })).toBe(false)
    expect(isVisibleMarketNews({ ...row, market: 'stock', title: '汇率影响上市公司业绩' })).toBe(true)
    expect(isVisibleMarketNews({ ...row, title: '公司关注汇率变化', symbols: [{ code: 'SSE:600036', name: '招商银行' }] })).toBe(true)
  })
})

import { describe, expect, it } from 'vitest'
import { isNewsItem, isNewsPayload, newsActivityCategories, newsMarketCategory } from './news-rules'

const item = { id: 'rss-100', title: '公司发布季度财报，营业收入增长', publisher: '本地新闻源', published_at: '2026-12-02T07:00:00Z', headline_only: true, summary: null, symbols: [] }
const payload = { source: 'postgresql', as_of: '2026-12-02T07:01:00Z', items: [item] }

describe('新闻契约与分类', () => {
  it('保留原始发布时间，只接受有来源和唯一编号的有效新闻', () => {
    expect(isNewsPayload(payload)).toBe(true)
    expect(payload.items[0]!.published_at).toBe('2026-12-02T07:00:00Z')
    expect(isNewsPayload({ ...payload, items: [item, item] })).toBe(false)
    expect(isNewsPayload({ ...payload, source: 'unknown' })).toBe(false)
    expect(isNewsItem({ ...item, published_at: '无效时间' })).toBe(false)
  })
  it('地区字段不冒充证券分类，宏观关键词和关联证券仍按原规则识别', () => {
    expect(newsMarketCategory({ ...item, market: 'CN' })).toBe('unknown')
    expect(newsMarketCategory({ ...item, title: '中国 CPI 数据发布' })).toBe('economic')
    expect(newsMarketCategory({ ...item, symbols: [{ code: 'SSE:600036', name: '招商银行' }] })).toBe('stock')
    expect(newsActivityCategories(item)).toEqual(['financial_statement'])
  })
  it('拒绝格式错误的关联证券，并兼容旧快照编号', () => {
    expect(isNewsItem({ ...item, symbols: [{ code: 'SSE-600036', name: '招商银行' }] })).toBe(false)
    expect(isNewsItem({ ...item, id: 'snapshot-0123456789abcdef' })).toBe(true)
  })
})

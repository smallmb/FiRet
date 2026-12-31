import { describe, expect, it } from 'vitest'
import { buildNexusSignals, getDefaultNexusSignals } from './nexus-signals'

describe('首页星云球体实时市场关联信号 (nexus-signals)', () => {
  it('空数据时返回 7 个克制且完整的默认节点', () => {
    const nodes = buildNexusSignals({})
    expect(nodes).toHaveLength(7)
    expect(nodes.map(n => n.id)).toEqual(getDefaultNexusSignals().map(n => n.id))
  })

  it('将真实指数、广度、板块、成分公司与相关快讯组装成双向关联链路', () => {
    const nodes = buildNexusSignals({
      cnOverview: {
        indices: [
          { symbol: 'SSE:000001', code: '000001', name: '上证综合指数', price: 3579.45, change_percent: -0.11 },
        ] as any,
        advancing_count: 3120,
        declining_count: 2210,
      },
      cnAnalysis: {
        sectors: [
          { sector_id: '1', name: '电子科技', change_percent: 1.2, stock_count: 743, market_cap: 1e12, dividend_yield_percent: null, volume: null },
          { sector_id: '2', name: '财务', change_percent: -0.51, stock_count: 295, market_cap: 2e12, dividend_yield_percent: null, volume: null },
        ],
        heatmap_members: [
          { symbol: 'SSE:688825', code: '688825', name: '长鑫科技', sector: '电子科技', industry: '半导体', price: 36.13, change_percent: 0.5, currency: 'CNY', volume: null },
          { symbol: 'SSE:601939', code: '601939', name: '建设银行', sector: '财务', industry: '大银行', price: 11.64, change_percent: -1.69, currency: 'CNY', volume: null },
        ],
      },
      newsItems: [
        {
          id: 'rss-1001',
          title: '长鑫科技先进存储产能持续爬坡',
          published_at: '2026-12-31T10:33:44+08:00',
          publisher: '同花顺快讯',
          summary: null,
          headline_only: true,
          symbols: [{ code: 'SSE:688825', name: '长鑫科技' }],
        },
      ],
    })

    expect(nodes).toHaveLength(7)
    expect(nodes[0]!.line1).toBe('上证综指')
    expect(nodes[0]!.line2).toBe('3,579.45 · -0.11%')
    expect(nodes[1]!.line2).toBe('涨 3,120 · 跌 2,210')
    expect(nodes[2]!.line1).toBe('电子科技')
    expect(nodes[2]!.relatedIds).toContain('stock-1')
    expect(nodes[3]!.line1).toBe('长鑫科技')
    expect(nodes[3]!.to).toBe('/symbols/SSE-688825')
    expect(nodes[3]!.relatedIds).toContain('sector-1')
    expect(nodes[3]!.relatedIds).toContain('news-1')
    expect(nodes[4]!.line1).toBe('财务')
    expect(nodes[5]!.line1).toBe('建设银行')
    expect(nodes[6]!.relatedIds).toContain('stock-1')
  })
})

import { createSSRApp, h } from 'vue'
import { renderToString } from '@vue/server-renderer'
import { describe, expect, it, vi } from 'vitest'
import QueryBlock from './QueryBlock.vue'

// 使用服务端渲染检查首次加载、空结果、失败和已有数据的展示。
async function renderBlock(data: unknown, busy = false, error = '', isEmpty?: (data: any) => boolean) {
  const query = { data, busy, error, refresh: vi.fn(async () => {}) }
  return renderToString(createSSRApp({
    render: () => h(QueryBlock, { query, market: 'CN', emptyText: '暂无测试数据', isEmpty }, {
      default: () => h('span', '已有结果'),
      loading: () => h('span', '加载占位'),
    }),
  }))
}

describe('市场区块数据状态', () => {
  it('首次加载显示占位，空数组和空对象统计显示对应空态', async () => {
    expect(await renderBlock(undefined, true)).toContain('加载占位')
    expect(await renderBlock([])).toContain('暂无测试数据')
    expect(await renderBlock({ sample_size: 0 }, false, '', data => data.sample_size === 0)).toContain('暂无测试数据')
  })

  it('请求失败保留重试入口，刷新失败时仍显示已有数据', async () => {
    const failed = await renderBlock(undefined, false, '加载失败')
    expect(failed).toContain('加载失败')
    expect(failed).toContain('重试')
    expect(failed).not.toContain('暂无测试数据')
    const stale = await renderBlock([1], false, '刷新失败，显示上次结果')
    expect(stale).toContain('已有结果')
    expect(stale).toContain('刷新失败')
  })
})

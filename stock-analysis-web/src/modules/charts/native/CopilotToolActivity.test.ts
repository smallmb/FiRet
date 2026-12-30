import { createSSRApp, ref } from 'vue'
import { renderToString } from '@vue/server-renderer'
import { describe, expect, it, vi } from 'vitest'
import CopilotToolActivity from './CopilotToolActivity.vue'

// 模拟工具片段，检查渲染内容不会包含参数或原始输出。
const state = vi.hoisted(() => ({ part: undefined as unknown }))
vi.mock('@assistant-ui/vue', () => ({
  useAuiState: (select: (value: { part: unknown }) => unknown) => ref(select({ part: state.part })),
}))

describe('工具状态展示', () => {
  it('只显示操作名称和状态', async () => {
    state.part = {
      type: 'tool-call', toolName: 'web_search', status: { type: 'complete' },
      args: { query: '内部查询参数' }, result: { error: '内部错误详情' },
    }
    const html = await renderToString(createSSRApp(CopilotToolActivity))
    expect(html).toContain('联网搜索')
    expect(html).toContain('执行失败')
    expect(html).not.toContain('内部查询参数')
    expect(html).not.toContain('内部错误详情')
    expect(html).not.toContain('web_search')
  })

  it('未知工具不显示内部名称', async () => {
    state.part = { type: 'tool-call', toolName: 'private_tool', status: { type: 'running' } }
    const html = await renderToString(createSSRApp(CopilotToolActivity))
    expect(html).toContain('研究查询')
    expect(html).toContain('执行中')
    expect(html).not.toContain('private_tool')
  })
})

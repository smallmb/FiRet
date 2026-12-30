<script setup lang="ts">
import { computed } from 'vue'
import { useAuiState } from '@assistant-ui/vue'
import { Wrench } from '@lucide/vue'

// 工具消息由 SDK 的消息片段作用域提供。
const part = useAuiState(state => state.part.type === 'tool-call' ? state.part : undefined)
const labels: Record<string, string> = {
  search_instruments: '查找证券', stock_quote: '证券行情', search_news: '搜索新闻',
  web_search: '联网搜索', read_webpage: '读取网页', search_company_news: '搜索公司新闻',
  price_history: '价格历史', technical_indicators: '技术指标', news_events: '新闻事件',
  company_financials: '财报与估值', market_snapshot: '市场指数', use_skill: '加载技能', run_agent: '专业代理研究',
}
// 仅显示面向用户的操作名称，不展示工具参数和原始结果。
const label = computed(() => part.value ? labels[part.value.toolName] || '研究查询' : '研究查询')
// 使用 Assistant UI 的片段状态；预览结果仍可能处于运行中。
const running = computed(() => part.value?.status.type === 'running' && !part.value.isError)
// 工具返回的业务错误也应显示为失败。
const failed = computed(() => !!part.value?.isError ||
  (!running.value && typeof (part.value?.result as Record<string, unknown> | undefined)?.error === 'string'))
const statusLabel = computed(() => {
  if (failed.value) return '执行失败'
  if (running.value) return '执行中'
  if (part.value?.status.type === 'requires-action') return '等待处理'
  return part.value?.result !== undefined && !part.value.isPreliminary ? '已完成' : '已中止'
})
</script>

<template>
  <div v-if="part" class="tool-activity">
      <span class="breathing-dot" :class="{ running, failed }" aria-hidden="true" />
      <Wrench :size="14" /> {{ label }}
      <span class="status">{{ statusLabel }}</span>
  </div>
</template>

<style scoped>
.tool-activity { display: flex; align-items: center; gap: 6px; margin: 6px 0; color: var(--color-text-secondary); font-size: 12px; }
.status { margin-left: auto; }
/* 完成后保留静态蓝点，仅运行中的工具显示呼吸动画。 */
.breathing-dot { width: 15px; height: 15px; flex: none; display: grid; place-items: center; }
.breathing-dot::before { content: ''; width: 6px; height: 6px; border-radius: 50%; background: var(--ai-accent); }
.breathing-dot.running::before { animation: breathe 1.2s ease-in-out infinite; }
.breathing-dot.failed::before { background: #d84c59; animation: none; }
@keyframes breathe { 50% { opacity: .45; box-shadow: 0 0 0 3px color-mix(in srgb, var(--ai-accent) 14%, transparent); } }
@media (prefers-reduced-motion: reduce) { .breathing-dot::before { animation: none; } }
</style>

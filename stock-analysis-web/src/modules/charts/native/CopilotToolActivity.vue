<script setup lang="ts">
import { computed } from 'vue'
import { useAuiState } from '@assistant-ui/vue'
import { Wrench } from '@lucide/vue'
import CopilotScrollArea from './CopilotScrollArea.vue'

// 工具消息由 SDK 的消息片段作用域提供。
const part = useAuiState(state => state.part.type === 'tool-call' ? state.part : undefined)
const labels: Record<string, string> = {
  search_instruments: '查找证券', stock_quote: '证券行情', search_news: '搜索新闻',
  web_search: '联网搜索', read_webpage: '读取网页', search_company_news: '搜索公司新闻',
  price_history: '价格历史', technical_indicators: '技术指标', news_events: '新闻事件',
  company_financials: '财报与估值', market_snapshot: '市场指数', use_skill: '加载技能', run_agent: '专业代理研究',
}
const label = computed(() => part.value ? labels[part.value.toolName] || part.value.toolName : '研究工具')
const detail = computed(() => {
  const args = part.value?.args as Record<string, unknown> | undefined
  const result = part.value?.result as Record<string, unknown> | undefined
  const period: Record<string, string> = { '5d': '近 5 天', '1mo': '近 1 个月', '3mo': '近 3 个月' }
  const range = args?.period || result?.period
  return [args?.symbol || result?.symbol, args?.query, typeof range === 'string' ? period[range] : '']
    .filter(Boolean).join(' · ')
})
const done = computed(() => part.value?.result !== undefined || part.value?.isError)
</script>

<template>
  <details v-if="part" class="tool-activity">
    <summary>
      <span class="breathing-dot" :class="{ running: !done, failed: part.isError }" aria-hidden="true" />
      <Wrench :size="14" /> {{ label }}<small v-if="detail">{{ detail }}</small>
      <span class="status">{{ part.isError ? '执行失败' : done ? '已完成' : '执行中' }}</span>
    </summary>
    <CopilotScrollArea v-if="part.args || part.result !== undefined" class="tool-output">
      <pre v-if="part.args">{{ JSON.stringify(part.args, null, 2) }}</pre>
      <pre v-if="part.result !== undefined">{{ JSON.stringify(part.result, null, 2) }}</pre>
    </CopilotScrollArea>
  </details>
</template>

<style scoped>
.tool-activity { margin: 6px 0; color: var(--color-text-secondary); font-size: 12px; }
summary { display: flex; align-items: center; gap: 6px; cursor: pointer; }
summary .status { margin-left: auto; }
summary small { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tool-output { margin-top: 6px; background: color-mix(in srgb, var(--color-text-secondary) 5%, transparent); }
pre { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.5; }
pre + pre { margin-top: 8px; }
/* 完成标记在原勾选图标的位置轻柔呼吸，不改变行高。 */
.breathing-dot { width: 15px; height: 15px; flex: none; display: grid; place-items: center; }
.breathing-dot::before { content: ''; width: 6px; height: 6px; border-radius: 50%; background: var(--ai-accent); animation: breathe 2s ease-in-out infinite; }
.breathing-dot.running::before { animation-duration: 1.2s; }
.breathing-dot.failed::before { background: #d84c59; animation: none; }
@keyframes breathe { 50% { opacity: .45; box-shadow: 0 0 0 3px color-mix(in srgb, var(--ai-accent) 14%, transparent); } }
@media (prefers-reduced-motion: reduce) { .breathing-dot::before { animation: none; } }
</style>

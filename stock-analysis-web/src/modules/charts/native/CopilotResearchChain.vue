<script setup lang="ts">
import { ref, watch } from 'vue'
import {
  AuiIf, ChainOfThoughtPrimitiveAccordionTrigger, ChainOfThoughtPrimitiveParts, useAui, useAuiState,
} from '@assistant-ui/vue'
import { ChevronDown } from '@lucide/vue'
import CopilotThinkingDots from './CopilotThinkingDots.vue'
import CopilotToolActivity from './CopilotToolActivity.vue'
import { isActiveThinkingGroup } from './thinking-visibility'

// 使用 SDK 的思考链作用域管理展开状态，生成结束后收起未手动操作的过程。
const aui = useAui()
const collapsed = useAuiState(state => state.chainOfThought.collapsed)
const hasReasoning = useAuiState(state => state.chainOfThought.parts.some(part => part.type === 'reasoning'))
// 单个片段结束时，模型可能仍在执行下一步研究。
const thinking = useAuiState(state => isActiveThinkingGroup(
  state.message.status?.type === 'running' || (state.message.isLast && state.thread.isRunning),
  state.message.parts, state.chainOfThought.parts, state.chainOfThought.status.type === 'running',
))
const generating = useAuiState(state =>
  state.message.status?.type === 'running' || (state.message.isLast && state.thread.isRunning))
const manuallyToggled = ref(false)
// 流式片段交替时保持已展开的内容，整轮结束后再收起一次。
watch([thinking, generating], ([active, running]) => {
  if (manuallyToggled.value) return
  if (!running) aui.chainOfThought.setCollapsed(true)
  else if (active) aui.chainOfThought.setCollapsed(false)
}, { immediate: true })
</script>

<template>
  <section class="research-chain">
    <ChainOfThoughtPrimitiveAccordionTrigger class="chain-trigger" @click="manuallyToggled = true">
      <CopilotThinkingDots v-if="thinking" class="chain-loading" />
      <span>{{ hasReasoning ? (thinking ? '正在思考' : '思考过程')
        : (thinking ? '正在研究' : '研究过程') }}</span>
      <ChevronDown :size="15" class="chevron" :class="{ expanded: !collapsed }" />
    </ChainOfThoughtPrimitiveAccordionTrigger>
    <AuiIf :condition="state => !state.chainOfThought.collapsed">
      <div class="chain-parts">
        <ChainOfThoughtPrimitiveParts v-slot="{ part }">
          <div v-if="part.type === 'reasoning'" class="reasoning-text">{{ part.text }}</div>
          <CopilotToolActivity v-else-if="part.type === 'tool-call'" />
        </ChainOfThoughtPrimitiveParts>
      </div>
    </AuiIf>
  </section>
</template>

<style scoped>
.research-chain { margin: 5px 0 12px; color: var(--color-text-secondary); font-size: 13px; }
.chain-trigger { display: inline-flex; align-items: center; gap: 5px; min-height: 28px; box-sizing: border-box; line-height: 18px; padding: 4px 0; border: 0; background: none; color: inherit; font: inherit; cursor: pointer; }
.chain-trigger:hover { color: var(--color-text-primary); }
.chevron { transition: transform .18s ease; }
.chevron.expanded { transform: rotate(180deg); }
.chain-parts { margin: 4px 0 0 7px; padding: 0 0 1px 13px; border-left: 1px solid var(--ai-border); }
.reasoning-text { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.65; margin: 5px 0 8px; }
.chain-loading { margin-right: 3px; color: var(--ai-accent); }
@media (prefers-reduced-motion: reduce) {
  .chevron { transition: none; }
}
</style>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import {
  ThreadPrimitiveMessages, ThreadPrimitiveViewport, useAuiState,
} from '@assistant-ui/vue'
import { Columns2, History, MessageSquarePlus, PanelRight, X } from '@lucide/vue'
import { setCopilotFloatingPosition, type CopilotContext } from '../../copilot/copilot-state'
import ChartCopilotMessage from './ChartCopilotMessage.vue'
import CopilotComposer from './CopilotComposer.vue'
import CopilotEdgeBlur from './CopilotEdgeBlur.vue'
import CopilotHistory from './CopilotHistory.vue'
import CopilotScrollLatest from './CopilotScrollLatest.vue'
import CopilotSuggestions from './CopilotSuggestions.vue'
import CopilotSplitHandle from './CopilotSplitHandle.vue'
import type { CopilotSkill } from './copilot-input'
import type { CopilotSession } from './copilot-sessions'
import type { ReasoningEffort } from './copilot-reasoning'

const props = defineProps<{
  context: CopilotContext; overlay: boolean; error: string; skillId: string; historyOpen: boolean; jumpRequest: number
  reasoningEffort: ReasoningEffort
  skills: CopilotSkill[]; skillsFailed: boolean
  session?: CopilotSession; sessions: CopilotSession[]
}>()
const emit = defineEmits<{
  close: []; toggleOverlay: []; newSession: []; select: [id: string]; history: [open: boolean]
  archive: [id: string, archived: boolean]; remove: [id: string]
  skill: [id: string]
  'update:reasoningEffort': [value: ReasoningEffort]
}>()
const messageCount = useAuiState(state => state.thread.messages.length)
const running = useAuiState(state => state.thread.isRunning)
const title = computed(() => props.session?.title || '新会话')
const scrollArea = ref<HTMLElement>()
let jumpFrame = 0
// 历史列表选择当前会话时，在布局更新后定位到最新消息。
watch(() => props.jumpRequest, async () => {
  await nextTick()
  cancelAnimationFrame(jumpFrame)
  jumpFrame = requestAnimationFrame(() => {
    const viewport = scrollArea.value?.querySelector<HTMLElement>('.thread-viewport')
    viewport?.scrollTo({ top: viewport.scrollHeight, behavior: 'instant' })
  })
})
onBeforeUnmount(() => cancelAnimationFrame(jumpFrame))
const dragging = ref(false)
let drag: { pointerId: number; x: number; y: number; left: number; top: number } | null = null

// 仅浮窗的标题区域可以拖动，工具按钮继续处理各自的操作。
function startDrag(event: PointerEvent) {
  if (!props.overlay || event.button !== 0 || (event.target as Element).closest('button, a, input, summary')) return
  const header = event.currentTarget as HTMLElement
  const rect = header.closest('.copilot')!.getBoundingClientRect()
  drag = { pointerId: event.pointerId, x: event.clientX, y: event.clientY, left: rect.left, top: rect.top }
  header.setPointerCapture(event.pointerId)
  dragging.value = true
  event.preventDefault()
}
function moveDrag(event: PointerEvent) {
  if (!drag || drag.pointerId !== event.pointerId) return
  setCopilotFloatingPosition(drag.left + event.clientX - drag.x, drag.top + event.clientY - drag.y)
}
function endDrag(event: PointerEvent) {
  if (!drag || drag.pointerId !== event.pointerId) return
  drag = null
  dragging.value = false
}
// 标题栏覆盖在会话上方，滚轮在标题栏时也滚动当前会话。
function scrollFromHeader(event: WheelEvent) {
  if (event.ctrlKey || !event.deltaY) return
  const header = event.currentTarget as HTMLElement
  const viewport = header.parentElement?.querySelector<HTMLElement>('.thread-viewport')
  if (!viewport) return
  const unit = event.deltaMode === WheelEvent.DOM_DELTA_LINE ? 16
    : event.deltaMode === WheelEvent.DOM_DELTA_PAGE ? viewport.clientHeight : 1
  event.preventDefault()
  viewport.scrollTop += event.deltaY * unit
}

function select(id: string) { emit('history', false); emit('select', id) }
function newSession() { emit('history', false); emit('newSession') }
</script>

<template>
  <section class="copilot" aria-label="AI 助手" @wheel.stop>
    <CopilotSplitHandle v-if="!overlay" />
    <header class="copilot-header" :class="{ draggable: overlay, dragging }"
      @pointerdown="startDrag" @pointermove="moveDrag" @pointerup="endDrag"
      @pointercancel="endDrag" @lostpointercapture="endDrag" @wheel="scrollFromHeader">
      <CopilotEdgeBlur edge="top" />
      <strong>{{ title }}</strong>

        <button data-cursor-hint="新建会话" aria-description="新建会话" class="icon-button" aria-label="新建会话" @click="newSession"><MessageSquarePlus :size="17" /></button>


        <button data-cursor-hint="历史会话" aria-description="历史会话" class="icon-button" aria-label="历史会话" @click="emit('history', true)"><History :size="17" /></button>


        <button :data-cursor-hint="overlay ? '切换为分栏' : '切换为浮层'" :aria-description="overlay ? '切换为分栏' : '切换为浮层'" class="icon-button" :aria-label="overlay ? '切换为分栏' : '切换为浮层'" @click="$emit('toggleOverlay')">
          <component :is="overlay ? Columns2 : PanelRight" :size="17" />
        </button>


        <button data-cursor-hint="关闭 AI 助手" aria-description="关闭 AI 助手" class="icon-button" aria-label="关闭 AI 助手" @click="$emit('close')"><X :size="18" /></button>

    </header>
    <div class="thread-body">
      <div ref="scrollArea" class="thread-scroll-area">
        <ThreadPrimitiveViewport class="thread-viewport">
          <div v-if="messageCount" class="messages" aria-live="polite">
            <ThreadPrimitiveMessages><ChartCopilotMessage /></ThreadPrimitiveMessages>
          </div>
          <CopilotSuggestions v-if="!running && !session?.archived" :context="context"
            :skills="skills" :skill-id="skillId" :empty="!messageCount" />
          <CopilotScrollLatest />
        </ThreadPrimitiveViewport>
      </div>
      <!-- 输入区位于滚动容器外，始终贴合面板底部。 -->
      <div class="active-composer">
        <CopilotEdgeBlur edge="bottom" />
        <button v-if="session?.archived" class="restore" @click="emit('archive', session.id, false)">恢复会话后继续提问</button>
        <CopilotComposer v-else :context="context" :error="error" :skill-id="skillId"
          :skills="skills" :skills-failed="skillsFailed"
          :reasoning-effort="reasoningEffort" @update:reasoning-effort="emit('update:reasoningEffort', $event)"
          @skill="emit('skill', $event)" />
      </div>
    </div>
    <CopilotHistory v-if="historyOpen" :sessions="sessions" :active-id="session?.id" :error="error"
      @select="select" @new-session="newSession" @close="emit('history', false)"
      @archive="(id, archived) => emit('archive', id, archived)" @remove="emit('remove', $event)" />
  </section>
</template>

<style scoped>
.copilot {
  /* 面板沿用页面背景，边框与控件从当前主题色生成。 */
  --ai-bg: var(--color-bg-primary, #000); --ai-text: var(--color-text-primary, #ddd);
  --ai-muted: var(--color-text-secondary, #969696); --ai-accent: #6385ff;
  --ai-surface: color-mix(in srgb, var(--ai-text) 6%, var(--ai-bg));
  --ai-border: color-mix(in srgb, var(--ai-text) 18%, var(--ai-bg));
  --ai-hover: color-mix(in srgb, var(--ai-text) 12%, var(--ai-bg));
  --copilot-toolbar-height: 49px;
  position: relative; width: 100%; height: 100%; min-height: 0; overflow: hidden; overscroll-behavior: contain;
  box-sizing: border-box; background: var(--ai-bg); color: var(--ai-text); border-left: 1px solid var(--ai-border);
}
.copilot-header { position: absolute; inset: 0 0 auto; z-index: 3; display: flex; align-items: center; gap: 4px; height: var(--copilot-toolbar-height); padding: 0 10px; }
.copilot-header.draggable { cursor: grab; touch-action: none; user-select: none; }
.copilot-header.dragging { cursor: grabbing; }
.copilot-header strong { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; font-weight: 600; }
.icon-button { display: grid; place-items: center; border: 0; border-radius: 7px; color: var(--ai-muted); cursor: pointer; background: none; }
.icon-button { width: 28px; height: 28px; flex: none; }
.icon-button:hover { background: var(--ai-hover); color: var(--ai-text); }
.thread-body { position: relative; display: flex; flex-direction: column; height: 100%; min-height: 0; }
.thread-scroll-area { position: relative; flex: 1; min-height: 0; }
/* 到达会话顶部或底部时，滚轮留在助手内。 */
.thread-viewport { height: 100%; overflow-y: auto; overflow-x: hidden; overscroll-behavior-y: contain; display: flex; flex-direction: column; scrollbar-width: none; }
/* 隐藏会话滚动条，保留滚轮、触控和键盘滚动。 */
.thread-viewport::-webkit-scrollbar { display: none; }
/* 消息菜单的层级限制在消息区域内，标题栏和输入区保持在上方。 */
.messages { isolation: isolate; flex: none; padding: calc(var(--copilot-toolbar-height) + 12px) 13px 12px; }
/* 打开消息菜单时，其他消息轻微淡化以突出当前消息。 */
.messages :deep(.message) { transition: opacity .16s ease; }
.messages:has(.menu-open) :deep(.message:not(.menu-open)) { opacity: .55; }
@media (prefers-reduced-motion: reduce) { .messages :deep(.message) { transition: none; } }
.active-composer { position: relative; z-index: 2; flex: none; padding: 10px 12px 12px; background: var(--ai-bg); }
.restore { width: 100%; padding: 12px; border: 1px solid var(--ai-border); border-radius: 12px; background: transparent; color: var(--ai-text); cursor: pointer; }
</style>

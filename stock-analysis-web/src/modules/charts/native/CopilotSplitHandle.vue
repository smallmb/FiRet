<script setup lang="ts">
import { onBeforeUnmount } from 'vue'
import { COPILOT_SPLIT_MIN } from '../../copilot/copilot-split'
import {
  copilotResizing, copilotSplitMaxWidth, copilotSplitWidth, saveCopilotSplitWidth, setCopilotSplitWidth,
} from '../../copilot/copilot-state'

let drag: { id: number; x: number; width: number } | null = null

// 捕获指针，拖出分隔线时仍能继续调整。
function start(event: PointerEvent) {
  if (event.button !== 0) return
  drag = { id: event.pointerId, x: event.clientX, width: copilotSplitWidth.value }
  const handle = event.currentTarget as HTMLElement
  handle.setPointerCapture(event.pointerId)
  copilotResizing.value = true
  event.preventDefault()
}
function move(event: PointerEvent) {
  if (drag?.id !== event.pointerId) return
  setCopilotSplitWidth(drag.width + drag.x - event.clientX)
}
function finish(event?: PointerEvent) {
  if (!drag || (event && event.pointerId !== drag.id)) return
  drag = null
  copilotResizing.value = false
  saveCopilotSplitWidth()
}
// 方向键也可以调整分栏宽度。
function resizeByKey(event: KeyboardEvent) {
  const width = event.key === 'ArrowLeft' ? copilotSplitWidth.value + 20
    : event.key === 'ArrowRight' ? copilotSplitWidth.value - 20
      : event.key === 'Home' ? COPILOT_SPLIT_MIN : event.key === 'End' ? copilotSplitMaxWidth.value : null
  if (width === null) return
  event.preventDefault()
  setCopilotSplitWidth(width)
  saveCopilotSplitWidth()
}
onBeforeUnmount(() => finish())
</script>

<template>
  <div class="split-handle" role="separator" aria-label="调整 AI 分栏宽度" aria-orientation="vertical"
    tabindex="0" :aria-valuemin="COPILOT_SPLIT_MIN" :aria-valuemax="copilotSplitMaxWidth"
    :aria-valuenow="copilotSplitWidth" :class="{ resizing: copilotResizing }"
    @pointerdown="start" @pointermove="move" @pointerup="finish" @pointercancel="finish"
    @lostpointercapture="finish" @keydown="resizeByKey" />
</template>

<style scoped>
.split-handle { position: absolute; z-index: 5; inset: 0 auto 0 0; width: 7px; cursor: col-resize; touch-action: none; }
.split-handle::after { content: ''; position: absolute; inset: 0 auto 0 0; width: 2px; background: transparent; transition: background .15s ease; }
.split-handle:hover::after, .split-handle:focus-visible::after, .split-handle.resizing::after { background: var(--ai-accent, #6385ff); }
.split-handle:focus-visible { outline: 1px solid var(--ai-accent, #6385ff); outline-offset: -1px; }
@media (max-width: 800px) { .split-handle { display: none; } }
</style>

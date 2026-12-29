<script setup lang="ts">
import { onBeforeUnmount } from 'vue'
import { ThreadPrimitiveScrollToBottom } from '@assistant-ui/vue'
import { ArrowDown } from '@lucide/vue'

// 沿用组件库的跳转状态，使用逐帧滚动控制长会话的过渡速度。
let frame = 0
let detach: (() => void) | undefined

function cancelJump() {
  if (frame) cancelAnimationFrame(frame)
  frame = 0
  detach?.()
  detach = undefined
}

function jumpToLatest(event: MouseEvent) {
  const button = event.target instanceof Element ? event.target.closest('button') : null
  if (!button || button.disabled) return
  const viewport = button.closest<HTMLElement>('.thread-viewport')
  if (!viewport) return
  // 阻止组件库立即发起原生滚动，由动画接管本次点击。
  event.preventDefault()
  cancelJump()
  const start = viewport.scrollTop
  const distance = viewport.scrollHeight - viewport.clientHeight - start
  if (distance <= 0) return
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    viewport.scrollTo({ top: viewport.scrollHeight, behavior: 'instant' })
    return
  }

  // 用户主动滚动或操作时立即取消动画，避免争抢滚动位置。
  const interrupt = () => cancelJump()
  const events = ['wheel', 'touchstart', 'pointerdown', 'keydown'] as const
  for (const type of events) viewport.addEventListener(type, interrupt, { passive: true })
  detach = () => { for (const type of events) viewport.removeEventListener(type, interrupt) }

  const duration = Math.min(1800, Math.max(1100, 900 + distance * .2))
  let started: number | undefined
  function animate(now: number) {
    started ??= now
    const progress = Math.min(1, (now - started) / duration)
    // 缓入缓出让长距离跳转的起点和终点保持平顺。
    const eased = progress < .5 ? 4 * progress ** 3 : 1 - (-2 * progress + 2) ** 3 / 2
    const bottom = Math.max(0, viewport!.scrollHeight - viewport!.clientHeight)
    viewport!.scrollTo({ top: start + (bottom - start) * eased, behavior: 'instant' })
    if (progress < 1) frame = requestAnimationFrame(animate)
    else cancelJump()
  }
  frame = requestAnimationFrame(animate)
}

onBeforeUnmount(cancelJump)
</script>

<template>
  <div class="jump-anchor" @click.capture="jumpToLatest">
    <ThreadPrimitiveScrollToBottom class="scroll-latest" aria-label="跳转到最新消息">
      <ArrowDown :size="16" />
    </ThreadPrimitiveScrollToBottom>
  </div>
</template>

<style scoped>
/* 按输入区的完整宽度居中，滚动条不影响按钮的对齐方式。 */
.jump-anchor {
  position: absolute; bottom: calc(100% + 10px); inset-inline: 0; z-index: 2;
  display: flex; justify-content: center; pointer-events: none;
}
.jump-anchor :deep(.scroll-latest) {
  display: grid; place-items: center; width: 34px; height: 34px; padding: 0;
  border: 1px solid var(--ai-border); border-radius: 50%;
  background: color-mix(in srgb, var(--ai-bg) 94%, transparent);
  color: var(--ai-text); backdrop-filter: blur(10px); box-shadow: 0 2px 8px #0002;
  cursor: pointer; pointer-events: auto; opacity: 1; visibility: visible;
  transform: translateY(0); transition: opacity .2s ease, transform .2s ease, visibility .2s;
}
.jump-anchor :deep(.scroll-latest:hover) { background: var(--ai-hover); }
.jump-anchor :deep(.scroll-latest:disabled) {
  opacity: 0; transform: translateY(5px); visibility: hidden; pointer-events: none;
}
@media (prefers-reduced-motion: reduce) { .jump-anchor :deep(.scroll-latest) { transition: none; } }
</style>

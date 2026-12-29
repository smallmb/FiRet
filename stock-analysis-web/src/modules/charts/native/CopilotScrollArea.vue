<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'
import { ScrollAreaRoot, ScrollAreaViewport, ScrollAreaScrollbar, ScrollAreaThumb } from 'reka-ui'

const shell = ref<HTMLElement>()
const content = ref<HTMLElement>()
const atTop = ref(true)
const atBottom = ref(true)
let viewport: HTMLElement | null = null
let observer: ResizeObserver | undefined

// 根据实际滚动位置决定两端是否显示模糊过渡。
function updateEdges() {
  if (!viewport) return
  atTop.value = viewport.scrollTop <= 1
  atBottom.value = viewport.scrollTop + viewport.clientHeight >= viewport.scrollHeight - 1
}

onMounted(() => {
  viewport = shell.value?.querySelector<HTMLElement>('[data-reka-scroll-area-viewport]') ?? null
  observer = new ResizeObserver(updateEdges)
  if (viewport) observer.observe(viewport)
  if (content.value) observer.observe(content.value)
  updateEdges()
})

onUnmounted(() => observer?.disconnect())
</script>

<template>
  <div ref="shell" class="copilot-scroll-area" :class="{ 'fade-top': !atTop, 'fade-bottom': !atBottom }">
    <ScrollAreaRoot type="auto" class="scroll-root">
      <ScrollAreaViewport class="scroll-viewport" @scroll="updateEdges">
        <div ref="content" class="scroll-content"><slot /></div>
      </ScrollAreaViewport>
      <ScrollAreaScrollbar orientation="vertical" class="scroll-track">
        <ScrollAreaThumb class="scroll-thumb" />
      </ScrollAreaScrollbar>
    </ScrollAreaRoot>
    <div class="edge edge-top" aria-hidden="true" />
    <div class="edge edge-bottom" aria-hidden="true" />
  </div>
</template>

<style scoped>
.copilot-scroll-area { position: relative; min-width: 0; border-radius: 10px; overflow: hidden; }
.scroll-root { position: relative; overflow: hidden; }
/* Reka 的视口包含多个根节点，样式需穿透到实际滚动元素。 */
.copilot-scroll-area :deep(.scroll-viewport) { max-height: 220px; width: 100%; }
.copilot-scroll-area :deep(.scroll-viewport:focus-visible) { outline: 1px solid var(--color-text-secondary); outline-offset: -1px; }
.scroll-content { padding: 9px 17px 9px 10px; }
/* 使用 Reka 的可拖动滚动条，宽度和颜色随现有主题变化。 */
.copilot-scroll-area :deep(.scroll-track) { top: 0; right: 0; bottom: 0; z-index: 2; display: flex; justify-content: center; width: 10px; padding: 3px 2px; box-sizing: border-box; }
.copilot-scroll-area :deep(.scroll-thumb) { position: relative; width: 5px !important; border-radius: 999px; background: color-mix(in srgb, var(--color-text-secondary) 55%, transparent); }
.copilot-scroll-area :deep(.scroll-thumb:hover) { background: var(--color-text-secondary); }
/* 只在仍有内容可滚动的一端显示渐变模糊。 */
.edge { position: absolute; z-index: 1; left: 0; right: 10px; height: 18px; pointer-events: none; opacity: 0; transition: opacity 160ms ease; backdrop-filter: blur(6px); -webkit-backdrop-filter: blur(6px); }
.edge-top { top: 0; mask-image: linear-gradient(to bottom, #000, transparent); -webkit-mask-image: linear-gradient(to bottom, #000, transparent); }
.edge-bottom { bottom: 0; mask-image: linear-gradient(to top, #000, transparent); -webkit-mask-image: linear-gradient(to top, #000, transparent); }
.fade-top .edge-top, .fade-bottom .edge-bottom { opacity: 1; }
@media (prefers-reduced-motion: reduce) { .edge { transition: none; } }
</style>

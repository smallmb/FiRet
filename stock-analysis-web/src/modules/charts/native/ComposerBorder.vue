<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, useId } from 'vue'

// 改编自 Antares 的输入框渐变边框，使用当前页面的主题色。
const host = ref<HTMLSpanElement | null>(null)
const geometry = ref({ width: 0, height: 0, radius: 16 })
const focused = ref(false)
const gradientId = useId()
const radius = computed(() => Math.min(geometry.value.radius, geometry.value.width / 2, geometry.value.height / 2))
let resize: ResizeObserver | undefined
let parent: HTMLElement | null = null

// 随输入内容的高度变化更新描边尺寸。
function measure() {
  if (!host.value || !parent) return
  const rect = host.value.getBoundingClientRect()
  geometry.value = {
    width: rect.width,
    height: rect.height,
    radius: parseFloat(getComputedStyle(parent).borderTopLeftRadius) || 16,
  }
}
function focusIn() { focused.value = true }
function focusOut(event: FocusEvent) {
  if (!(event.relatedTarget instanceof Node && parent?.contains(event.relatedTarget))) focused.value = false
}
onMounted(() => {
  parent = host.value?.parentElement || null
  if (!parent || !host.value) return
  resize = new ResizeObserver(measure)
  resize.observe(host.value)
  parent.addEventListener('focusin', focusIn)
  parent.addEventListener('focusout', focusOut)
  focused.value = parent.contains(document.activeElement)
  measure()
})
onBeforeUnmount(() => {
  resize?.disconnect()
  parent?.removeEventListener('focusin', focusIn)
  parent?.removeEventListener('focusout', focusOut)
})
</script>

<template>
  <span ref="host" class="composer-border" aria-hidden="true">
    <svg v-if="geometry.width > 0 && geometry.height > 0" :width="geometry.width" :height="geometry.height"
      :viewBox="'0 0 ' + geometry.width + ' ' + geometry.height" fill="none" class="border-svg"
      data-testid="composer-border">
      <defs>
        <linearGradient :id="gradientId" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop class="border-stop" offset="0%"
            :style="{ stopColor: focused ? 'var(--ai-accent)' : 'var(--ai-muted)', stopOpacity: focused ? .55 : .35 }" />
          <stop class="border-stop" offset="100%"
            :style="{ stopColor: focused ? 'var(--ai-accent)' : 'var(--ai-muted)', stopOpacity: focused ? 1 : .5 }" />
        </linearGradient>
      </defs>
      <rect class="border-path" x=".5" y=".5" :width="geometry.width - 1" :height="geometry.height - 1"
        :rx="radius" :ry="radius" pathLength="100" :stroke="'url(#' + gradientId + ')'"
        stroke-width="1" stroke-linecap="round" />
    </svg>
  </span>
</template>

<style scoped>
.composer-border { position: absolute; inset: 0; pointer-events: none; z-index: 1; }
.border-svg { display: block; overflow: visible; }
@keyframes border-draw { from { stroke-dashoffset: 100; } to { stroke-dashoffset: 0; } }
.border-path { stroke-dasharray: 100; stroke-dashoffset: 100; animation: border-draw 1.2s cubic-bezier(.4, 0, .2, 1) forwards; }
.border-stop { transition: stop-color .3s ease, stop-opacity .3s ease; }
@media (prefers-reduced-motion: reduce) {
  .border-path { animation: none; stroke-dashoffset: 0; }
  .border-stop { transition: none; }
}
</style>

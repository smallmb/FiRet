<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { blendDots, DOT_PATTERNS, nextDotPattern, type DotPattern } from './thinking-dots'

const grid = ref<HTMLElement>()
let frame = 0
let preference: MediaQueryList | undefined
let dots: HTMLElement[] = []
let previous: DotPattern = 'diagonal'
let current: DotPattern = 'diagonal'
let elapsed = 0
let last = 0
let switchedAt = 0
let duration = 3.5

// 直接更新点的样式，避免每一帧触发 Vue 组件渲染。
function animate(now: number) {
  if (last) elapsed += Math.min((now - last) / 1000, 0.05)
  last = now
  if (elapsed - switchedAt >= duration) {
    previous = current
    current = nextDotPattern(current)
    switchedAt = elapsed
    duration = 3.2 + Math.random() * 1.6
  }
  const progress = (elapsed - switchedAt) / 0.9
  dots.forEach((dot, index) => {
    const brightness = blendDots(previous, current, index, elapsed, progress)
    dot.style.opacity = String(0.25 + brightness * 0.75)
    dot.style.transform = `scale(${0.78 + brightness * 0.4})`
  })
  frame = requestAnimationFrame(animate)
}

function updateMotion() {
  cancelAnimationFrame(frame)
  last = 0
  if (preference?.matches) {
    dots.forEach(dot => { dot.style.opacity = ''; dot.style.transform = '' })
  } else {
    frame = requestAnimationFrame(animate)
  }
}

onMounted(() => {
  dots = Array.from(grid.value?.children || []) as HTMLElement[]
  current = DOT_PATTERNS[Math.floor(Math.random() * DOT_PATTERNS.length)]!
  previous = current
  preference = window.matchMedia('(prefers-reduced-motion: reduce)')
  preference.addEventListener('change', updateMotion)
  updateMotion()
})
onBeforeUnmount(() => {
  cancelAnimationFrame(frame)
  preference?.removeEventListener('change', updateMotion)
})
</script>

<template>
  <!-- 点阵在不同波形之间平滑切换，表示助手正在生成内容。 -->
  <span ref="grid" class="thinking-dots" aria-hidden="true"><i v-for="dot in 16" :key="dot" /></span>
</template>

<style scoped>
.thinking-dots { display: inline-grid; grid-template-columns: repeat(4, 3px); gap: 2px; align-items: center; flex: none; }
.thinking-dots i { width: 3px; height: 3px; border-radius: 50%; background: currentColor; opacity: .65; }
</style>

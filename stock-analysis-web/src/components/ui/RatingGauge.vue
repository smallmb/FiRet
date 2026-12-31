<script setup lang="ts">
import { computed, ref } from 'vue'

export interface GaugeSegment {
  label: string
  color: string
  range: [number, number]
}

const props = withDefaults(defineProps<{
  score: number | null
  caption: string
  variant?: 'technical' | 'analyst'
  size?: 'sm' | 'md' | 'lg'
  busy?: boolean
}>(), {
  variant: 'technical',
  size: 'md',
  busy: false,
})

const hoveredIndex = ref<number | null>(null)

const segments = computed<GaugeSegment[]>(() => {
  if (props.variant === 'analyst') {
    return [
      { label: '强烈卖出', color: '#ff9800', range: [-1, -0.5] },
      { label: '卖出', color: '#f57c00', range: [-0.5, -0.1] },
      { label: '持有', color: '#9598a1', range: [-0.1, 0.1] },
      { label: '买入', color: '#089981', range: [0.1, 0.5] },
      { label: '强烈买入', color: '#26a69a', range: [0.5, 1] },
    ]
  }
  return [
    { label: '强烈卖出', color: '#f23645', range: [-1, -0.5] },
    { label: '卖出', color: '#b22833', range: [-0.5, -0.1] },
    { label: '中立', color: '#9598a1', range: [-0.1, 0.1] },
    { label: '买入', color: '#2962ff', range: [0.1, 0.5] },
    { label: '强烈买入', color: '#5b9cf6', range: [0.5, 1] },
  ]
})

const clampedScore = computed(() => {
  if (props.score == null || !Number.isFinite(props.score)) return null
  return Math.max(-1, Math.min(1, props.score))
})

const activeSegmentIndex = computed(() => {
  const s = clampedScore.value
  if (s == null) return -1
  if (s < -0.5) return 0
  if (s < -0.1) return 1
  if (s <= 0.1) return 2
  if (s <= 0.5) return 3
  return 4
})

// 指针角度：-1 对应 -76deg，0 对应 0deg，+1 对应 +76deg，留出端点视觉呼吸感。
const needleAngle = computed(() => (clampedScore.value == null ? 0 : clampedScore.value * 76))

const activeCaption = computed(() => {
  if (props.busy && clampedScore.value == null) return '…'
  if (hoveredIndex.value != null) return segments.value[hoveredIndex.value]?.label || props.caption
  return props.caption
})

const captionColor = computed(() => {
  if (props.busy && clampedScore.value == null) return 'var(--color-text-secondary, #787b86)'
  const idx = hoveredIndex.value != null ? hoveredIndex.value : activeSegmentIndex.value
  if (idx < 0) return 'var(--color-text-secondary, #787b86)'
  return segments.value[idx]?.color || 'var(--color-text-primary, #f2f2f2)'
})

// 5 段圆角弧线，每段占 36°，两端留 5.5° 间隙确保圆角端帽不粘连。
function arcPath(index: number): string {
  const r = 74
  const cx = 100
  const cy = 96
  const startDeg = 180 - index * 36 - 4.5
  const endDeg = 180 - (index + 1) * 36 + 4.5
  const toXY = (deg: number) => {
    const rad = (deg * Math.PI) / 180
    return `${(cx + r * Math.cos(rad)).toFixed(2)} ${(cy - r * Math.sin(rad)).toFixed(2)}`
  }
  return `M ${toXY(startDeg)} A ${r} ${r} 0 0 1 ${toXY(endDeg)}`
}

const widthClass = computed(() => (props.size === 'lg' ? 'gauge-lg' : props.size === 'sm' ? 'gauge-sm' : 'gauge-md'))
</script>

<template>
  <div class="rating-gauge" :class="[widthClass, { 'is-refreshing': busy && clampedScore != null }]">
    <svg
      viewBox="0 0 200 116"
      class="rating-gauge-svg"
      role="img"
      :aria-label="`${caption}${clampedScore != null ? `（评分 ${clampedScore.toFixed(2)}）` : ''}`"
    >
      <!-- 5 段圆角仪表弧 -->
      <path
        v-for="(seg, idx) in segments"
        :key="seg.label"
        :d="arcPath(idx)"
        :stroke="seg.color"
        stroke-width="8.5"
        stroke-linecap="round"
        fill="none"
        class="rating-gauge-arc"
        :class="{
          'is-active': idx === activeSegmentIndex || idx === hoveredIndex,
          'is-dimmed': activeSegmentIndex >= 0 && idx !== activeSegmentIndex && idx !== hoveredIndex,
        }"
        @mouseenter="hoveredIndex = idx"
        @mouseleave="hoveredIndex = null"
      >
        <title>{{ seg.label }}</title>
      </path>

      <!-- 锥形指针与中心轴帽：有数据时保持挂载，切换周期平滑旋转而不闪烁重绘 -->
      <g
        v-if="clampedScore != null"
        class="rating-gauge-needle"
        :style="{ transform: `rotate(${needleAngle}deg)` }"
      >
        <path
          d="M 96.4 96 L 99.1 37 Q 100 34.8 100.9 37 L 103.6 96 A 3.6 3.6 0 1 1 96.4 96 Z"
          fill="currentColor"
        />
        <circle cx="100" cy="96" r="5.5" fill="currentColor" />
        <circle cx="100" cy="96" r="2.2" class="rating-gauge-hub" />
      </g>
      <circle v-else cx="100" cy="96" r="4.5" fill="currentColor" opacity="0.35" />
    </svg>

    <div class="rating-gauge-caption" :style="{ color: captionColor }">
      {{ activeCaption }}
    </div>
  </div>
</template>

<style scoped>
.rating-gauge {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-inline: auto;
  color: var(--color-text-primary, var(--region-ink, #d1d4dc));
  transition: opacity 160ms ease;
}
.rating-gauge.is-refreshing {
  opacity: 0.78;
}
.gauge-sm { width: min(100%, 200px); }
.gauge-md { width: min(100%, 248px); }
.gauge-lg { width: min(100%, 284px); }

.rating-gauge-svg {
  width: 100%;
  height: auto;
  display: block;
  overflow: visible;
}

.rating-gauge-arc {
  cursor: pointer;
  transition: opacity 180ms ease, stroke-width 180ms ease;
}
.rating-gauge-arc.is-dimmed {
  opacity: 0.42;
}
.rating-gauge-arc.is-active {
  opacity: 1;
  stroke-width: 9.5;
}

.rating-gauge-needle {
  transform-origin: 100px 96px;
  transition: transform 460ms cubic-bezier(0.22, 1, 0.36, 1);
  color: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #e2e8f0)) 82%, transparent);
}
.rating-gauge-hub {
  fill: var(--color-bg-primary, var(--region-bg, #000));
}

.rating-gauge-caption {
  margin-top: 6px;
  font-size: 18px;
  line-height: 24px;
  font-weight: 600;
  letter-spacing: 0.01em;
  transition: color 180ms ease;
}

@media (prefers-reduced-motion: reduce) {
  .rating-gauge-arc,
  .rating-gauge-needle,
  .rating-gauge-caption {
    transition: none;
  }
}
</style>

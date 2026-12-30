<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Primitive, PopoverRoot, PopoverAnchor, PopoverPortal, PopoverContent, PopoverArrow, ToggleGroupRoot, ToggleGroupItem } from 'reka-ui'
import { number, percent } from '../site/market-site-api'
import type { Breadth } from './api'
import { gaugePoints, gaugeSide, gaugeReading, tweenPercent, type Distribution } from './breadth-model'

const props = defineProps<{
  title: string
  labels: string[]
  options: { label: string; value: Distribution | null; eligible?: number }[]
  kind: string
  data: Breadth
}>()
const selected = ref('')
const active = computed(() => props.options.find(option => option.label === selected.value) ?? props.options[0])
const value = computed(() => active.value?.value)
const host = ref<HTMLElement>()
const failed = ref(false)
const benchmark = computed(() => props.kind === 'benchmark')
const colors = computed(() => benchmark.value ? ['outperform', 'lag'] : ['rise', 'fall'])
const palette = computed(() => benchmark.value
  ? { left: 'var(--region-outperform, #2962ff)', right: 'var(--region-lag, #ff9800)' }
  : { left: 'var(--region-rise, var(--color-up, #f23645))', right: 'var(--region-fall, var(--color-down, #089981))' })
const colorVars = {
  '--region-rise': 'var(--color-up, #f23645)',
  '--region-fall': 'var(--color-down, #089981)',
} as const
const side = ref<0 | 1 | null>(null)
const reading = computed(() => value.value ? gaugeReading(value.value, side.value) : null)
const displayed = ref(reading.value?.percent ?? 0)
watch(() => reading.value?.percent, (target, previous, cleanup) => {
  if (target == null) return
  const from = displayed.value
  if (previous == null || target === from || matchMedia('(prefers-reduced-motion: reduce)').matches) {
    displayed.value = target
    return
  }
  const start = performance.now()
  let frame = requestAnimationFrame(step)
  function step(now: number) {
    const progress = (now - start) / 320
    displayed.value = tweenPercent(from, target!, progress)
    if (progress < 1) frame = requestAnimationFrame(step)
  }
  // Vue 在换边、切换周期以及组件卸载时取消尚未执行的动画帧。
  cleanup(() => cancelAnimationFrame(frame))
})
const volume = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })
const detail = computed(() => {
  const index = side.value
  const pair = value.value
  if (index == null || !pair) return null
  const shares = props.data.metrics[index ? 'down_volume' : 'up_volume']
  const net = props.data.metrics.net_advances
  return {
    label: props.labels[index],
    count: index ? pair.right : pair.left,
    ratio: reading.value?.percent,
    quantity: shares == null ? '—' : volume.format(shares),
    net: (net != null && net > 0 ? '+' : '') + number(net),
    color: benchmark.value ? (index ? 'text-lag' : 'text-outperform') : (index ? 'text-fall' : 'text-rise'),
  }
})

// 将可缩放画布上的指针坐标换算为图表坐标，移动到中心或移出即清除高亮。
function inspect(event: PointerEvent) {
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect()
  if (!value.value || !rect.width || !rect.height) return
  side.value = gaugeSide((event.clientX - rect.left) * 352 / rect.width - 176,
    176 - (event.clientY - rect.top) * 184 / rect.height, value.value.percent)
}
watch(() => active.value?.label, () => { side.value = null })
function select(label: unknown) {
  if (typeof label === 'string' && label) selected.value = label
}

const colorFallbacks: Record<string, string> = {
  rise: '#f23645',
  fall: '#089981',
  outperform: '#2962ff',
  lag: '#ff9800',
}

// G2 管理点阵半圆绘制，文字与图例使用同一份统计结果，跟随主题及红涨绿跌偏好即时重绘。
watch(host, async (element, _, cleanup) => {
  if (!element) return
  let disposed = false
  let raf = 0
  let chart: import('@antv/g2').Chart | undefined
  const scheduleRender = () => {
    if (raf || disposed) return
    raf = requestAnimationFrame(() => {
      raf = 0
      void render()
    })
  }
  const resize = new ResizeObserver(scheduleRender)
  const theme = new MutationObserver(scheduleRender)
  const stop = watch([() => value.value?.percent, side], () => { void render() })
  window.addEventListener('firet:preferences-change', scheduleRender)
  cleanup(() => {
    disposed = true
    if (raf) cancelAnimationFrame(raf)
    window.removeEventListener('firet:preferences-change', scheduleRender)
    stop()
    resize.disconnect()
    theme.disconnect()
    chart?.destroy()
  })
  async function render() {
    if (!element || !chart || !value.value || !element.clientWidth || disposed) return
    const style = getComputedStyle(element)
    const range = colors.value.map(key => {
      const value = style.getPropertyValue('--region-' + key).trim()
      if (value) return value
      if (key === 'rise') return style.getPropertyValue('--color-up').trim() || colorFallbacks.rise
      if (key === 'fall') return style.getPropertyValue('--color-down').trim() || colorFallbacks.fall
      return colorFallbacks[key]
    })
    try {
      chart.options({
        type: 'point', padding: 0, margin: 0, inset: 0, animate: false,
        width: element.clientWidth, height: element.clientHeight,
        data: gaugePoints(value.value.percent),
        encode: { x: 'x', y: 'y', color: 'group', shape: 'point', size: element.clientWidth / 59 },
        scale: {
          x: { domain: [-176, 176], nice: false },
          y: { domain: [-8, 176], nice: false },
          color: { domain: ['left', 'right'], range },
        },
        style: {
          lineWidth: 0,
          fillOpacity: (point: { group: string }) => side.value == null || point.group === (side.value ? 'right' : 'left') ? 1 : 0.28,
        },
        axis: false, legend: false, tooltip: false,
      })
      await chart.render()
      if (!disposed) failed.value = false
    } catch (err) {
      if (!disposed) {
        console.warn('[BreadthGauge] Failed to render G2 chart:', err)
        failed.value = true
      }
    }
  }
  try {
    const { Chart } = await import('@antv/g2')
    if (disposed) return
    chart = new Chart({ container: element, width: element.clientWidth, height: element.clientHeight })
    theme.observe(document.documentElement, { attributes: true })
    resize.observe(element)
    void render()
  } catch (err) {
    if (!disposed) {
      console.warn('[BreadthGauge] Failed to initialize G2 chart:', err)
      failed.value = true
    }
  }
}, { flush: 'post' })
</script>
<template>
  <article class="breadth-card min-w-0">
    <div class="flex min-h-7 flex-wrap items-center justify-between gap-2">
      <h4 class="text-base font-semibold text-ink md:text-lg">{{ title }}</h4>
      <ToggleGroupRoot v-if="options.length > 1" type="single" :model-value="active?.label"
        :aria-label="title + '周期'" class="flex items-center gap-1" @update:model-value="select">
        <ToggleGroupItem v-for="option in options" :key="option.label" :value="option.label"
          class="h-7 rounded-lg border-0 bg-transparent px-2 font-sans text-xs font-medium text-subtle hover:bg-hovered data-[state=on]:bg-hovered data-[state=on]:text-ink md:text-sm">
          {{ option.label }}
        </ToggleGroupItem>
      </ToggleGroupRoot>
    </div>
    <div v-if="value && reading" class="mt-3">
      <PopoverRoot :open="!!detail" @update:open="open => { if (!open) side = null }">
        <PopoverAnchor as-child>
          <div @pointermove="inspect" @pointerdown="inspect" @pointerleave="side = null" @pointercancel="side = null"
            class="relative mx-auto aspect-[44/23] w-full max-w-[260px] touch-pan-y md:max-w-[336px]">
            <!-- G2 会修改挂载节点定位，外层单独负责比例，避免跨断点沿用旧高度。 -->
            <div class="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
              <div ref="host" class="size-full"/>
            </div>
            <div :aria-label="(reading.tied ? '持平' : labels[reading.index]) + reading.percent + '%'" role="img" class="pointer-events-none absolute inset-x-0 bottom-0 text-center font-semibold tabular-nums">
              <div class="text-[28px] leading-tight text-ink md:text-[34px]">{{ displayed }}%</div>
              <div class="text-sm text-subtle md:text-base">{{ reading.tied ? '持平' : labels[reading.index] }}</div>
            </div>
          </div>
        </PopoverAnchor>
        <PopoverPortal>
          <PopoverContent v-if="detail" side="top" :side-offset="2" :collision-padding="10" :style="colorVars"
            @open-auto-focus.prevent @close-auto-focus.prevent @interact-outside.prevent
            class="stock-breadth-hint pointer-events-none z-[6010] min-w-48 max-w-[90vw] rounded bg-hint p-2 font-sans text-sm font-medium text-ink tabular-nums shadow-lg" role="tooltip">
            <div class="flex items-center justify-between gap-6">
              <span class="inline-flex items-center gap-2"><span class="size-2 rounded-full bg-current" :class="detail.color"/>{{ detail.label }}</span>
              <span>{{ number(detail.count) }} ({{ detail.ratio }}%)</span>
            </div>
            <template v-if="kind === 'advance'">
              <div class="my-1.5 flex justify-between border-x-0 border-y border-solid border-subtle/40 py-1.5">
                {{ side ? '下跌' : '上涨' }}成交量<span :class="detail.color">{{ detail.quantity }}</span>
              </div>
              <div class="flex justify-between">涨跌家数净额<span :class="(data.metrics.net_advances ?? 0) > 0 ? 'text-rise' : (data.metrics.net_advances ?? 0) < 0 ? 'text-fall' : ''">{{ detail.net }}</span></div>
              <div class="flex justify-between">A/D 比率<span>{{ data.metrics.ad_ratio?.toFixed(2) ?? '—' }}</span></div>
            </template>
            <div v-else-if="kind === 'highs'" class="mt-1.5 flex justify-between gap-6 border-0 border-t border-solid border-subtle/40 pt-1.5">
              新高与新低合计<span>{{ number(value.left + value.right) }} / {{ number(active?.eligible) }}</span>
            </div>
            <div v-else-if="benchmark && active?.label === '1个月'" class="mt-1.5 flex justify-between gap-5 border-0 border-t border-solid border-subtle/40 pt-1.5">
              <span>等权重相对{{ data.benchmark_name }} · 1个月</span>
              <span>{{ percent(data.metrics.equal_weight_vs_benchmark_spread_21d) }}</span>
            </div>
            <PopoverArrow class="fill-hint"/>
          </PopoverContent>
        </PopoverPortal>
      </PopoverRoot>
      <div class="mt-3 flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs tabular-nums">
        <Primitive as="button" type="button" v-for="(label,i) in labels" :key="label"
          class="inline-flex items-center gap-1.5 border-0 bg-transparent px-1 py-0.5 font-sans text-xs text-subtle hover:text-ink"
          @focus="side = i ? 1 : 0" @blur="side = null" @keydown.esc="side = null"
          @mouseenter="side = i ? 1 : 0" @mouseleave="side = null" @click="side = i ? 1 : 0">
          <span class="size-2 rounded-full" :style="{ backgroundColor: i ? palette.right : palette.left }"/>
          {{ label }} {{ number(i ? value.right : value.left) }} ({{ i ? 100 - value.percent : value.percent }}%)
        </Primitive>
      </div>
      <p v-if="failed" class="pt-2 text-center text-xs text-subtle">图形加载失败，已显示统计值</p>
    </div>
    <p v-else class="grid min-h-40 place-items-center text-sm text-subtle" role="status">该周期暂无可比较数据</p>
  </article>
</template>
<style scoped>
.breadth-card {
  --region-rise: var(--color-up, #f23645);
  --region-fall: var(--color-down, #089981);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  border: 1px solid color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 10%, transparent);
  background: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 3%, transparent);
  border-radius: 16px;
  padding: 18px 20px;
  transition: border-color 150ms ease;
}
.breadth-card:hover {
  border-color: color-mix(in srgb, var(--color-text-primary, var(--region-ink, #ddd)) 18%, transparent);
}
@media (prefers-reduced-motion: reduce) {
  .breadth-card {
    transition: none;
  }
}
</style>

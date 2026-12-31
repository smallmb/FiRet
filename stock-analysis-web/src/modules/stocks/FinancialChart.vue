<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Chart } from '@antv/g2'
import { prefersReducedMotion } from '../charts/chart-transition'
import { stockAmount, stockNumber } from './stock-page-model'

interface FinancialDatum {
  period: string
  metric: string
  value: number
  currency?: string
  unit?: string
}

const props = defineProps<{
  data: FinancialDatum[]
  percent?: boolean
  kind?: 'bars' | 'line' | 'donut'
}>()

const host = ref<HTMLElement>()
const failed = ref(false)
let chart: Chart | undefined
let renderedKind: string | undefined
let themeObserver: MutationObserver | undefined
let visibility: IntersectionObserver | undefined
let disposed = false
let drawing = false
let queued = false
let visible = false

const PALETTE = ['#5b9cf6', '#ffab40', '#089981', '#b35cff']

function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]!))
}

function formatAxisPeriod(period: string): string {
  if (/^\d{4}-12-31$/.test(period)) return period.slice(0, 4)
  if (/^\d{4}-\d{2}-\d{2}$/.test(period)) {
    const month = Number(period.slice(5, 7))
    if (month === 3) return `${period.slice(0, 4)}Q1`
    if (month === 6) return `${period.slice(0, 4)}Q2`
    if (month === 9) return `${period.slice(0, 4)}Q3`
  }
  return period
}

function formatAxisValue(value: number, perShare: boolean): string {
  if (!Number.isFinite(value)) return '—'
  if (props.percent) return `${Number(value.toFixed(1))}%`
  if (perShare) return stockNumber(value)
  const abs = Math.abs(value)
  if (abs >= 1e8) return `${(value / 1e8).toLocaleString('zh-CN', { maximumFractionDigits: 0 })}亿`
  if (abs >= 1e4) return `${(value / 1e4).toLocaleString('zh-CN', { maximumFractionDigits: 0 })}万`
  return Number(value.toFixed(2)).toLocaleString('zh-CN')
}

function formatTooltipValue(value: number, datum?: FinancialDatum): string {
  if (!Number.isFinite(value)) return '—'
  if (props.percent) return `${stockNumber(value)}%`
  const isPerShare = datum?.unit === 'currency_per_share'
  const currency = datum?.currency ? ` ${datum.currency}${isPerShare ? '/股' : ''}` : ''
  return `${isPerShare ? stockNumber(value) : stockAmount(value)}${currency}`
}

// 图表进入可视区域后才加载和绘制；串行更新，避免切主题时并发销毁正在渲染的画布。
async function draw() {
  if (disposed || !visible) return
  if (drawing) {
    queued = true
    return
  }
  drawing = true
  failed.value = false
  try {
    if (!props.data.length || !host.value) {
      chart?.destroy()
      chart = undefined
      renderedKind = undefined
      return
    }
    const { Chart } = await import('@antv/g2')
    if (disposed) return

    const isDark = document.documentElement.dataset.theme === 'dark'
    const css = getComputedStyle(document.documentElement)
    const textColor = css.getPropertyValue('--region-muted').trim() || css.getPropertyValue('--color-text-secondary').trim() || (isDark ? '#9598a1' : '#63666d')
    const gridColor = isDark ? 'rgba(255,255,255,0.08)' : 'rgba(19,23,34,0.08)'
    const surfaceBg = isDark ? '#14171f' : '#ffffff'
    const tooltipBorder = isDark ? 'rgba(255,255,255,0.14)' : 'rgba(19,23,34,0.12)'
    const tooltipInk = isDark ? '#f2f4f8' : '#131722'
    const tooltipSubtle = isDark ? '#9ba3b4' : '#63666d'

    const currentKind = props.kind || 'bars'
    // 同一图表形态切换年度/季度数据时复用已有 G2 实例原地更新，避免销毁画布产生白屏闪烁。
    if (chart && renderedKind !== currentKind) {
      chart.destroy()
      chart = undefined
    }
    const instance = chart ?? new Chart({
      container: host.value,
      autoFit: true,
      height: 276,
      marginTop: 6,
      paddingTop: 'auto',
      paddingBottom: 'auto',
      paddingLeft: 'auto',
      paddingRight: 12,
    })
    chart = instance
    renderedKind = currentKind

    const donut = props.kind === 'donut'
    const isLine = props.kind === 'line'
    const perShare = props.data.every(row => row.unit === 'currency_per_share')
    const metrics = [...new Set(props.data.map(row => row.metric))]
    const metricColorMap = new Map(metrics.map((m, idx) => [m, PALETTE[idx % PALETTE.length]!]))

    // 按 period 与 metric 建立快速查找表，保证悬停任意柱/点时都能显示该周期全部指标的完整数值。
    const byPeriod = new Map<string, FinancialDatum[]>()
    for (const row of props.data) {
      const list = byPeriod.get(row.period) ?? []
      list.push(row)
      byPeriod.set(row.period, list)
    }

    const renderTooltip = (_event: unknown, payload: { title?: string; items?: Array<{ name?: string; value?: unknown; color?: string }> }) => {
      const periodKey = payload.title || ''
      const periodRows = byPeriod.get(periodKey)

      if (donut) {
        const items = payload.items || []
        const rowsHtml = items.map(item => {
          const matched = props.data.find(d => d.metric === item.name)
          const num = Number(item.value ?? matched?.value)
          const color = item.color || metricColorMap.get(String(item.name || '')) || PALETTE[0]
          return `<div style="display:flex;align-items:center;justify-content:space-between;gap:16px;font-size:12px;line-height:20px;">
            <span style="display:inline-flex;align-items:center;gap:6px;color:${tooltipSubtle};">
              <span style="width:8px;height:8px;border-radius:999px;background:${color};flex-shrink:0;"></span>
              ${escapeHtml(String(item.name || ''))}
            </span>
            <strong style="font-weight:600;color:${tooltipInk};font-variant-numeric:tabular-nums;">${escapeHtml(formatTooltipValue(num, matched))}</strong>
          </div>`
        }).join('')
        return `<div style="min-width:168px;padding:10px 12px;border-radius:10px;background:${surfaceBg};border:1px solid ${tooltipBorder};box-shadow:0 10px 28px rgba(0,0,0,${isDark ? '0.52' : '0.14'});font-family:inherit;">${rowsHtml}</div>`
      }

      const displayRows = periodRows?.length
        ? periodRows.map(row => ({
            name: row.metric,
            text: formatTooltipValue(row.value, row),
            color: metricColorMap.get(row.metric) || PALETTE[0],
          }))
        : (payload.items || []).map(item => ({
            name: String(item.name || ''),
            text: formatTooltipValue(Number(item.value)),
            color: item.color || PALETTE[0],
          }))

      const rowsHtml = displayRows.map(row => `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:18px;font-size:12px;line-height:20px;">
          <span style="display:inline-flex;align-items:center;gap:7px;color:${tooltipSubtle};white-space:nowrap;">
            <span style="width:8px;height:8px;border-radius:2px;background:${row.color};flex-shrink:0;"></span>
            ${escapeHtml(row.name)}
          </span>
          <strong style="font-weight:600;color:${tooltipInk};font-variant-numeric:tabular-nums;white-space:nowrap;">${escapeHtml(row.text)}</strong>
        </div>`).join('')

      return `<div style="min-width:184px;padding:10px 12px;border-radius:10px;background:${surfaceBg};border:1px solid ${tooltipBorder};box-shadow:0 10px 28px rgba(0,0,0,${isDark ? '0.55' : '0.14'});font-family:inherit;">
        <div style="margin-bottom:6px;padding-bottom:5px;border-bottom:1px solid ${tooltipBorder};font-size:12px;font-weight:600;color:${tooltipInk};font-variant-numeric:tabular-nums;">${escapeHtml(periodKey)}</div>
        <div style="display:flex;flex-direction:column;gap:3px;">${rowsHtml}</div>
      </div>`
    }

    const tooltipConfig = {
      shared: !donut,
      css: { '.g2-tooltip': { background: 'transparent', padding: '0', 'box-shadow': 'none', 'z-index': '6200' } },
      render: renderTooltip,
    }
    const commonTheme = {
      type: (isDark ? 'dark' : 'light') as 'dark' | 'light',
      view: { viewFill: 'transparent', plotFill: 'transparent' },
    }
    const commonAxis = {
      x: {
        title: false,
        tick: false,
        line: false,
        labelFill: textColor,
        labelFillOpacity: 1,
        labelFontSize: 12,
        labelFormatter: (v: string) => formatAxisPeriod(String(v)),
      },
      y: {
        title: false,
        tick: false,
        line: false,
        labelFill: textColor,
        labelFillOpacity: 1,
        labelFontSize: 12,
        labelFormatter: (v: number) => formatAxisValue(v, perShare),
        grid: true,
        gridStroke: gridColor,
        gridLineDash: [0, 0],
      },
    }
    const commonLegend = {
      color: {
        title: false,
        position: 'top',
        itemLabelFill: textColor,
        itemLabelFontSize: 12,
        itemMarker: isLine ? 'smooth' : 'square',
      },
    }

    const commonAnimate = prefersReducedMotion()
      ? false
      : {
          enter: { duration: 320, easing: 'ease-out' },
          update: { duration: 420, easing: 'ease-out' },
          exit: { duration: 220, easing: 'ease-out' },
        }

    if (isLine) {
      instance.options({
        type: 'view',
        data: props.data,
        theme: commonTheme,
        animate: commonAnimate,
        scale: { color: { range: PALETTE }, y: { nice: true } },
        axis: commonAxis,
        legend: commonLegend,
        interaction: {
          tooltip: {
            ...tooltipConfig,
            crosshairs: true,
            crosshairsStroke: isDark ? 'rgba(255,255,255,0.22)' : 'rgba(19,23,34,0.2)',
            crosshairsLineDash: [3, 3],
          },
        },
        children: [
          ...(metrics.length === 1
            ? [{
                type: 'area',
                encode: { x: 'period', y: 'value', color: 'metric' },
                style: { fillOpacity: isDark ? 0.16 : 0.12 },
                tooltip: false,
              }]
            : []),
          {
            type: 'line',
            encode: { x: 'period', y: 'value', color: 'metric' },
            style: { lineWidth: 2.2 },
            tooltip: {
              title: 'period',
              items: [{ channel: 'y', field: 'value' }],
            },
          },
          {
            type: 'point',
            encode: { x: 'period', y: 'value', color: 'metric' },
            style: {
              r: 4,
              stroke: isDark ? '#000' : '#fff',
              lineWidth: 1.5,
            },
            tooltip: false,
          },
        ],
      })
    } else if (donut) {
      instance.options({
        type: 'interval',
        data: props.data,
        animate: commonAnimate,
        encode: { y: 'value', color: 'metric' },
        transform: [{ type: 'stackY' }],
        coordinate: { type: 'theta', innerRadius: 0.74 },
        scale: { color: { range: PALETTE } },
        theme: commonTheme,
        axis: false,
        legend: commonLegend,
        style: { stroke: isDark ? '#000' : '#fff', lineWidth: 2 },
        tooltip: {
          items: [{ channel: 'y', field: 'value' }],
        },
        interaction: {
          elementHighlight: true,
          tooltip: tooltipConfig,
        },
      })
    } else {
      instance.options({
        type: 'interval',
        data: props.data,
        animate: commonAnimate,
        encode: { x: 'period', y: 'value', color: 'metric' },
        transform: [{ type: 'dodgeX' }],
        scale: { color: { range: PALETTE }, y: { nice: true } },
        theme: commonTheme,
        axis: commonAxis,
        legend: commonLegend,
        style: {
          radiusTopLeft: 4,
          radiusTopRight: 4,
          maxWidth: 30,
        },
        state: {
          active: { fillOpacity: 1 },
          inactive: { fillOpacity: 0.52 },
        },
        tooltip: {
          title: 'period',
          items: [{ channel: 'y', field: 'value' }],
        },
        interaction: {
          elementHighlightByX: true,
          tooltip: tooltipConfig,
        },
      })
    }

    await instance.render()
  } catch (err) {
    if (!disposed) {
      console.warn('[FinancialChart] Failed to render chart:', err)
      failed.value = true
    }
  } finally {
    drawing = false
    if (queued && !disposed) {
      queued = false
      void draw()
    }
  }
}

watch(() => [props.data, props.percent, props.kind], draw)
onMounted(() => {
  visibility = new IntersectionObserver(
    entries => {
      visible = entries.some(entry => entry.isIntersecting)
      if (visible) void draw()
    },
    { rootMargin: '400px' },
  )
  if (host.value) visibility.observe(host.value)
  themeObserver = new MutationObserver(draw)
  themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
  window.addEventListener('firet:preferences-change', draw)
})
onBeforeUnmount(() => {
  disposed = true
  visibility?.disconnect()
  themeObserver?.disconnect()
  window.removeEventListener('firet:preferences-change', draw)
  chart?.destroy()
})
</script>

<template>
  <div class="financial-chart" :aria-label="data.map(row => `${row.period} ${row.metric} ${row.value}`).join('；')">
    <div v-show="data.length" ref="host" class="financial-canvas" />
    <p v-if="!data.length" class="financial-empty">暂无数据</p>
    <p v-if="failed" role="alert" class="financial-empty">图表暂不可用</p>
  </div>
</template>

<style scoped>
.financial-chart {
  min-width: 0;
  min-height: 276px;
}
.financial-canvas {
  height: 276px;
}
.financial-empty {
  display: grid;
  place-items: center;
  min-height: 240px;
  margin: 0;
  font-size: 14px;
  color: var(--color-text-secondary);
}
</style>

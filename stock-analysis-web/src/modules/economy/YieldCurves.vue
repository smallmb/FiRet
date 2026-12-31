<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Chart } from '@antv/g2'
import { TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import { prefersReducedMotion } from '../charts/chart-transition'
import { requestRaw } from '../../platform/http'

interface Curve { days: number; date: string; values: number[] }
type CurveRow = Curve & { color: string; visible: boolean; label: string }

const curves = ref<CurveRow[]>([])
const terms = ['3M', '6M', '1Y', '3Y', '5Y', '7Y', '10Y', '30Y']
const mode = ref('chart')
const status = ref('正在加载中债国债收益率曲线…')
const chartHost = ref<HTMLElement>()
const controller = new AbortController()
let chart: Chart | null = null
let themeObserver: MutationObserver | undefined

const chartData = computed(() =>
  curves.value
    .filter(curve => curve.visible)
    .flatMap(curve =>
      curve.values.map((val, idx) => ({
        term: terms[idx] ?? `${idx}`,
        series: `${curve.label}（${curve.date}）`,
        value: Number(val.toFixed(3)),
        color: curve.color,
      })),
    ),
)

function renderChart() {
  if (!chartHost.value || mode.value !== 'chart' || !curves.value.length) return
  const isDark = document.documentElement.dataset.theme === 'dark'
  const textColor = isDark ? '#9ba3b0' : '#57606a'
  const gridColor = isDark ? 'rgba(255,255,255,0.08)' : 'rgba(15,23,42,0.08)'
  const tipBg = isDark ? '#1a1f2e' : '#ffffff'
  const tipBorder = isDark ? 'rgba(255,255,255,0.14)' : 'rgba(15,23,42,0.12)'
  const tipText = isDark ? '#eef2f6' : '#0f172a'

  if (!chart) {
    chart = new Chart({
      container: chartHost.value,
      autoFit: true,
      height: 360,
      paddingTop: 24,
      paddingRight: 20,
      paddingBottom: 36,
      paddingLeft: 48,
    })
  } else {
    chart.clear()
  }

  const visibleCurves = curves.value.filter(c => c.visible)
  chart
    .data(chartData.value)
    .theme({ type: (isDark ? 'dark' : 'light') as 'dark' | 'light' })
    .animate(prefersReducedMotion() ? false : { enter: { duration: 320, easing: 'ease-out' }, update: { duration: 420, easing: 'ease-out' } })
    .encode('x', 'term')
    .encode('y', 'value')
    .encode('color', 'series')
    .scale('x', { domain: terms })
    .scale('color', { range: visibleCurves.map(c => c.color) })
    .axis('x', {
      title: false,
      labelFill: textColor,
      tick: false,
      line: false,
    })
    .axis('y', {
      title: false,
      labelFill: textColor,
      labelFormatter: (v: number) => `${Number(v).toFixed(2)}%`,
      gridStroke: gridColor,
      gridLineDash: [0, 0],
    })
    .legend('color', {
      position: 'top',
      itemLabelFill: textColor,
    })
    .interaction('tooltip', {
      shared: true,
      render: (_event: unknown, { title, items }: { title: string; items: Array<{ name: string; value: string; color: string }> }) => {
        const rows = items
          .map(
            it => `<div style="display:flex;align-items:center;justify-content:space-between;gap:14px;margin-top:4px;font-variant-numeric:tabular-nums">
              <span style="display:inline-flex;align-items:center;gap:6px"><i style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${it.color}"></i>${it.name}</span>
              <strong>${Number(it.value).toFixed(3)}%</strong>
            </div>`,
          )
          .join('')
        return `<div style="background:${tipBg};color:${tipText};border:1px solid ${tipBorder};border-radius:10px;padding:10px 12px;font-size:12.5px;box-shadow:0 8px 24px rgba(0,0,0,0.2)">
          <div style="font-weight:600;margin-bottom:4px">期限 ${title}</div>${rows}
        </div>`
      },
    })

  chart.line().style('lineWidth', 2.5).style('shape', 'smooth')
  chart.point().encode('shape', 'point').style('r', 3.5).tooltip(false)
  void chart.render()
}

// 使用中债实际披露期限，节假日向前取最近观察日。
onMounted(async () => {
  themeObserver = new MutationObserver(() => renderChart())
  themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
  try {
    const { data } = await requestRaw<{ data: Curve[] }>({ url: '/market/public/yield', signal: controller.signal, timeout: 25000 })
    curves.value = data.data.map(row => ({
      ...row,
      visible: true,
      color: row.days === 0 ? '#2962ff' : row.days === 30 ? '#f7525f' : '#ff9800',
      label: row.days === 0 ? '最近披露' : row.days === 30 ? '30天前' : '365天前',
    }))
    status.value = '来源 · 中债国债收益率曲线'
    await nextTick()
    renderChart()
  } catch {
    status.value = '中债收益率暂不可用'
  }
})

watch([mode, chartData], async () => {
  if (mode.value !== 'chart') {
    chart?.destroy()
    chart = null
    return
  }
  await nextTick()
  renderChart()
})

onBeforeUnmount(() => {
  controller.abort()
  themeObserver?.disconnect()
  chart?.destroy()
})
</script>
<template>
  <p role="status">{{ status }}</p>
  <template v-if="curves.length">
    <TabsRoot v-model="mode">
      <TabsList class="yield-tabs" aria-label="收益率视图">
        <TabsTrigger value="chart">图表</TabsTrigger>
        <TabsTrigger value="map">概览</TabsTrigger>
      </TabsList>
    </TabsRoot>
    <div class="yield-chart">
      <div v-if="mode === 'chart'" ref="chartHost" class="yield-g2-host" role="img" aria-label="中国国债期限收益率曲线" />
      <div v-else class="yield-map">
        <strong>中国</strong>
        <span>{{ curves[0]?.values[6]?.toFixed(3) }}%</span>
        <small>10年国债收益率 · {{ curves[0]?.date }}</small>
      </div>
    </div>
    <h2>比较收益率</h2>
    <div class="yield-table">
      <table>
        <thead>
          <tr><th>国家/地区</th><th>日期</th><th v-for="term in terms" :key="term">{{ term }}</th></tr>
        </thead>
        <tbody>
          <tr v-for="curve in curves" :key="curve.date">
            <td><label><input v-model="curve.visible" type="checkbox" /><i :style="{ background: curve.color }" />中国</label></td>
            <td>{{ curve.label }}：{{ curve.date }}</td>
            <td v-for="(value, index) in curve.values" :key="index">{{ value.toFixed(3) }}%</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="yield-note">已展示中债国债全部可用观察期。</p>
  </template>
</template>
<style scoped>.yield-tabs{display:inline-flex;gap:8px;margin-bottom:24px}.yield-tabs button{border:0;border-radius:20px;padding:8px 16px;background:var(--color-bg-secondary,#787b8620);color:inherit;font:inherit;cursor:pointer}.yield-tabs [data-state=active]{background:var(--color-text-primary,#fff);color:var(--color-bg-primary,#000)}.yield-chart{min-height:360px}.yield-g2-host{width:100%;height:360px}.yield-map{height:360px;display:flex;align-items:center;justify-content:center;flex-direction:column;background:#2962ff18;border-radius:12px;gap:16px}.yield-map strong{font-size:30px}.yield-map span{font-size:48px;color:#2962ff;font-variant-numeric:tabular-nums}.yield-map small{color:var(--color-text-secondary)}h2{font-size:18px;font-weight:600;line-height:24px;margin:48px 0 24px}.yield-table{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap}th,td{text-align:right;padding:18px 14px;border-bottom:1px solid var(--color-border,#787b8630);font-variant-numeric:tabular-nums}th{font-weight:400;color:var(--color-text-secondary)}th:first-child,td:first-child{text-align:left}td label{display:flex;gap:8px;align-items:center;cursor:pointer}i{height:8px;width:8px;border-radius:50%}.yield-note{margin-top:16px;font-size:13px;color:var(--color-text-secondary)}</style>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { requestRaw } from '../../platform/http'
import type { IndexQuote } from './index-quote-api'
const props = defineProps<{ quotes: IndexQuote[] }>()
type Point = [number, number]
interface Feature { properties: { name?: string; adcode?: number }; geometry: { type: string; coordinates: Point[][] | Point[][][] } }
interface Region { id: number; name: string; path: string; symbol?: string }
interface View { x: number; y: number; w: number; h: number }
const regions = ref<Region[]>([]), failed = ref(false), busy = ref(false), zoom = ref(0)
const view = ref<View>({ x: 0, y: 0, w: 650, h: 540 }), full = ref<View>({ ...view.value })
const svg = ref<SVGSVGElement>(), host = ref<HTMLElement>(), tooltip = ref<{ text: string; x: number; y: number }>()
const abort = new AbortController()
const quoteMap = computed(() => new Map(props.quotes.map(quote => [quote.symbol, quote])))
const provinceSymbols: Record<number, string> = { 310000: 'SSE:000001', 440000: 'SZSE:399001', 810000: 'HKEX:HSI' }
const project = ([longitude, latitude]: Point): Point => [(longitude - 73) * 10.8, (54 - latitude) * 13.3]
const marker = project([114.17, 22.32])
const colors = [
  'color-mix(in srgb, var(--color-down, #089981) 80%, #000)',
  'var(--color-down, #089981)',
  'color-mix(in srgb, var(--color-down, #089981) 55%, var(--color-bg-primary, #fff))',
  '#c5c5c5',
  'color-mix(in srgb, var(--color-up, #f23645) 55%, var(--color-bg-primary, #fff))',
  'var(--color-up, #f23645)',
  'color-mix(in srgb, var(--color-up, #f23645) 80%, #000)',
]
const viewBox = computed(() => `${view.value.x} ${view.value.y} ${view.value.w} ${view.value.h}`)
function color(region: Region) { const change = region.symbol ? quoteMap.value.get(region.symbol)?.change_percent : null; return change == null ? 'var(--china-map-unavailable)' : colors[3 + Math.sign(change) * Math.min(3, Math.ceil(Math.abs(change)))] }
function describe(region: Region) { const quote = region.symbol ? quoteMap.value.get(region.symbol) : undefined; return quote ? `${region.name} · ${quote.name} ${quote.change_percent == null ? '—' : quote.change_percent.toFixed(2) + '%'}` : region.name }
function show(region: Region, event: MouseEvent | FocusEvent) {
  if (!host.value || drag) return
  const rect = host.value.getBoundingClientRect(), node = (event.currentTarget as Element).getBoundingClientRect()
  const x = event instanceof MouseEvent ? event.clientX : node.left + node.width / 2, y = event instanceof MouseEvent ? event.clientY : node.top + node.height / 2
  tooltip.value = { text: describe(region), x: Math.max(4, Math.min(x - rect.left + 12, rect.width - 230)), y: Math.max(4, y - rect.top + 12) }
}
function clamp(next: View) { const base = full.value; view.value = { ...next, x: Math.max(base.x, Math.min(next.x, base.x + base.w - next.w)), y: Math.max(base.y, Math.min(next.y, base.y + base.h - next.h)) } }
function setZoom(level: number, anchor?: Point) {
  const current = view.value, [x, y] = anchor || [current.x + current.w / 2, current.y + current.h / 2]
  zoom.value = Math.max(0, Math.min(4, level)); const scale = 1.4 ** zoom.value, w = full.value.w / scale, h = full.value.h / scale
  clamp({ x: x - (x - current.x) * w / current.w, y: y - (y - current.y) * h / current.h, w, h }); tooltip.value = undefined
}
function wheel(event: WheelEvent) { const transform = svg.value?.getScreenCTM(); if (transform) { const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(transform.inverse()); setZoom(zoom.value - Math.sign(event.deltaY), [point.x, point.y]) } }
let drag: { id: number; x: number; y: number } | undefined
function down(event: PointerEvent) { if (!zoom.value || event.button !== 0) return; drag = { id: event.pointerId, x: event.clientX, y: event.clientY }; svg.value?.setPointerCapture(event.pointerId); tooltip.value = undefined }
function move(event: PointerEvent) { if (drag?.id !== event.pointerId) return; const scale = svg.value?.getScreenCTM()?.a || 1; clamp({ ...view.value, x: view.value.x - (event.clientX - drag.x) / scale, y: view.value.y - (event.clientY - drag.y) / scale }); drag.x = event.clientX; drag.y = event.clientY }
async function load() {
  if (busy.value) return
  busy.value = true; failed.value = false
  try {
    const { data } = await requestRaw<{ features: Feature[] }>({ baseURL: '/', url: '/static/data/markets/china-regions.geojson', signal: abort.signal })
    if (abort.signal.aborted) return
    const points: Point[] = []
    regions.value = data.features.map((feature, index) => {
      const polygons = feature.geometry.type === 'Polygon' ? [feature.geometry.coordinates as Point[][]] : feature.geometry.coordinates as Point[][][]
      const path = polygons.flatMap(polygon => polygon.map(ring => { const projected = ring.map(project); points.push(...projected); return 'M' + projected.map(point => point.map(value => value.toFixed(2)).join(',')).join('L') + 'Z' })).join('')
      return { id: feature.properties.adcode || index, name: feature.properties.name || '', symbol: provinceSymbols[Number(feature.properties.adcode)], path }
    })
    const bounds = points.reduce((box, [x, y]) => ({ minX: Math.min(box.minX, x), minY: Math.min(box.minY, y), maxX: Math.max(box.maxX, x), maxY: Math.max(box.maxY, y) }), { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity })
    full.value = { x: bounds.minX - 6, y: bounds.minY - 6, w: bounds.maxX - bounds.minX + 12, h: bounds.maxY - bounds.minY + 12 }
    view.value = { ...full.value }; zoom.value = 0
  } catch (err) {
    if (!abort.signal.aborted) {
      console.warn('[ChinaIndexMap] Failed to load map geojson:', err)
      failed.value = true
    }
  }
  finally { if (!abort.signal.aborted) busy.value = false }
}
onMounted(load); onBeforeUnmount(() => abort.abort())
</script>
<template>
  <div id="china-index-map" ref="host" :aria-busy="busy">
    <div class="china-map-zoom" role="group" aria-label="地图缩放"><button :disabled="zoom === 4 || busy" aria-label="放大地图" @click="setZoom(zoom + 1)">+</button><button :disabled="zoom === 0" aria-label="缩小地图" @click="setZoom(zoom - 1)">−</button><button :disabled="zoom === 0" @click="setZoom(0)">复位</button></div>
    <svg ref="svg" :viewBox="viewBox" :class="{ 'is-zoomed': zoom > 0 }" aria-label="中国大陆和香港指数地图" @wheel.prevent="wheel" @pointerdown="down" @pointermove="move" @lostpointercapture="drag = undefined">
      <path v-for="region in regions" :key="region.id" :d="region.path" :fill="color(region)" fill-rule="evenodd" :tabindex="region.name ? 0 : undefined" :aria-label="describe(region)" @pointermove="show(region, $event)" @focus="show(region, $event)" @pointerleave="tooltip = undefined" @blur="tooltip = undefined"/>
      <circle v-if="regions.length" :cx="marker[0]" :cy="marker[1]" r="4" :fill="color({ id: 810000, name: '香港', path: '', symbol: 'HKEX:HSI' })" tabindex="0" aria-label="香港恒生指数" @pointermove="show({ id: 810000, name: '香港', path: '', symbol: 'HKEX:HSI' }, $event)" @pointerleave="tooltip = undefined"/>
    </svg>
    <output v-if="tooltip" :style="{ left: `${tooltip.x}px`, top: `${tooltip.y}px` }">{{ tooltip.text }}</output>
    <div v-if="failed" role="alert">地图加载失败 <button @click="load">重试</button></div>
    <div class="china-map-legend"><span v-for="(label, index) in ['≤ −3%', '−2%', '−1%', '0%', '+1%', '+2%', '≥ +3%']" :key="label" :style="{ '--swatch': colors[index] }">{{ label }}</span></div>
  </div>
</template>
<style scoped>
/* 地理边界为静态路径，报价、悬停、缩放和拖动均由 Vue 状态驱动。 */
#china-index-map{position:relative;min-width:0;--china-map-unavailable:#e9e9e9;--china-map-border:var(--color-bg-primary,#fff)}:global(.theme-dark #china-index-map){--china-map-unavailable:#383b43}svg{display:block;width:100%;height:clamp(250px,34vw,455px)}svg.is-zoomed{cursor:grab;touch-action:none}path,circle{stroke:var(--china-map-border);stroke-width:.7;vector-effect:non-scaling-stroke}path:focus-visible,circle:focus-visible{stroke:#2962ff;stroke-width:1.4;outline:none}.china-map-zoom{position:absolute;top:4px;right:4px;z-index:2;display:flex;gap:4px}.china-map-zoom button{min-width:32px;height:32px;padding:0 8px;border:1px solid #787b8666;border-radius:6px;background:var(--color-bg-primary);color:inherit;cursor:pointer}.china-map-zoom button:disabled{opacity:.45;cursor:default}output{position:absolute;z-index:3;pointer-events:none;padding:7px 10px;border-radius:6px;background:#282828;color:#fff;font-size:13px;font-variant-numeric:tabular-nums;max-width:calc(100% - 8px)}.china-map-legend{display:flex;margin:12px auto 0;width:min(90%,700px);text-align:center;font-size:12px;font-variant-numeric:tabular-nums}.china-map-legend span{flex:1;padding-bottom:4px;border-bottom:7px solid var(--swatch)}
</style>

import { computed, onBeforeUnmount, ref, shallowRef, watch, type Ref } from 'vue'
import type { ChartCopilotContext } from '../charts/native/chart-copilot'
import { clampSplitWidth, COPILOT_SPLIT_DEFAULT, splitMaxWidth } from './copilot-split'

// 页头与图表共用侧栏状态，切换路由时保留对话。
export const copilotOpen = ref(false)
export type CopilotDisplayMode = 'split' | 'overlay'
const displayKey = 'firet-copilot-display'
function readDisplayMode(): CopilotDisplayMode {
  try { return localStorage.getItem(displayKey) === 'overlay' ? 'overlay' : 'split' }
  catch { return 'split' }
}
// 展示方式属于本机界面偏好，分栏和浮层共享同一设置。
export const copilotDisplayMode = ref<CopilotDisplayMode>(readDisplayMode())
watch(copilotDisplayMode, mode => {
  try { localStorage.setItem(displayKey, mode) } catch { /* 浏览器禁用存储时保留本次选择。 */ }
})
export const copilotOverlay = computed(() => copilotDisplayMode.value === 'overlay')
// 浮窗位置在页面切换和关闭后保留，并限制在当前窗口内。
const viewport = ref({ width: window.innerWidth, height: window.innerHeight })
const splitWidthKey = 'firet-copilot-split-width'
function readSplitWidth(): number {
  try {
    const saved = Number(localStorage.getItem(splitWidthKey))
    return saved > 0 && Number.isFinite(saved) ? saved : COPILOT_SPLIT_DEFAULT
  } catch { return COPILOT_SPLIT_DEFAULT }
}
const preferredSplitWidth = ref(readSplitWidth())
export const copilotSplitMaxWidth = computed(() => splitMaxWidth(viewport.value.width))
export const copilotSplitWidth = computed(() => clampSplitWidth(preferredSplitWidth.value, viewport.value.width))
export const copilotResizing = ref(false)
export function setCopilotSplitWidth(width: number) {
  preferredSplitWidth.value = clampSplitWidth(width, viewport.value.width)
}
export function saveCopilotSplitWidth() {
  try { localStorage.setItem(splitWidthKey, String(preferredSplitWidth.value)) } catch { /* 保留本次调整。 */ }
}
const floatingPosition = ref<{ x: number; y: number } | null>(null)
const floatingSize = computed(() => ({
  width: Math.min(420, Math.max(1, viewport.value.width - 16)),
  height: Math.min(680, Math.max(1, viewport.value.height - 16)),
}))
function clampPosition(x: number, y: number) {
  return {
    x: Math.max(8, Math.min(x, viewport.value.width - floatingSize.value.width - 8)),
    y: Math.max(8, Math.min(y, viewport.value.height - floatingSize.value.height - 8)),
  }
}
export function updateCopilotViewport() {
  viewport.value = { width: window.innerWidth, height: window.innerHeight }
}
export function setCopilotFloatingPosition(x: number, y: number) {
  floatingPosition.value = clampPosition(x, y)
}
export const copilotFloatingStyle = computed(() => {
  const { width, height } = floatingSize.value
  const { x, y } = clampPosition(
    floatingPosition.value?.x ?? viewport.value.width - width - 16,
    floatingPosition.value?.y ?? 80,
  )
  return { position: 'fixed' as const, left: x + 'px', top: y + 'px', right: 'auto', bottom: 'auto',
    width: width + 'px', height: height + 'px', zIndex: 1002 }
})
export function toggleCopilotDisplay() {
  copilotDisplayMode.value = copilotOverlay.value ? 'split' : 'overlay'
}
export const activeChartContext = shallowRef<ChartCopilotContext | null>(null)

export interface PageCopilotContext { path: string; instrumentName?: string; instrumentKind?: 'stock' | 'index' }
export type CopilotContext = ChartCopilotContext | PageCopilotContext

// 详情页提供已加载的证券名称，供助手生成自然的入口问题。
export const activeDetailInstrument = shallowRef<{ symbol: string; name: string; kind: 'stock' | 'index' } | null>(null)
export function useCopilotInstrument(symbol: string, name: Readonly<Ref<string>>, kind: 'stock' | 'index') {
  watch(name, value => {
    activeDetailInstrument.value = { symbol, name: value, kind }
  }, { immediate: true })
  onBeforeUnmount(() => {
    if (activeDetailInstrument.value?.symbol === symbol) activeDetailInstrument.value = null
  })
}

export function toggleCopilot() { copilotOpen.value = !copilotOpen.value }

// 页面仅提供导航信息，业务数据由助手调用后端工具获取。
export function pageSnapshot(path: string) {
  const content = document.querySelector<HTMLElement>('.route-content')
  return { path: path.slice(0, 2048), title: (content?.querySelector('h1')?.textContent?.trim() || document.title).slice(0, 512) }
}

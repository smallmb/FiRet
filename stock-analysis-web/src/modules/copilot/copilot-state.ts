import { computed, effectScope, onBeforeUnmount, ref, shallowRef, watch, type Ref } from 'vue'
import { useStorage } from '@vueuse/core'
import type { ChartCopilotContext } from '../charts/native/chart-copilot'
import { clampSplitWidth, COPILOT_SPLIT_DEFAULT, splitMaxWidth } from './copilot-split'

// 页头与图表共用侧栏状态，切换路由时保留对话。
export const copilotOpen = ref(false)
export type CopilotDisplayMode = 'split' | 'overlay'
export const copilotResizing = ref(false)

const displayKey = 'firet-copilot-display'
const splitWidthKey = 'firet-copilot-split-width'

const copilotScope = effectScope(true)

const persisted = copilotScope.run(() => {
  const copilotDisplayMode = useStorage<CopilotDisplayMode>(displayKey, 'split', undefined, {
    serializer: {
      read: value => (value === 'overlay' ? 'overlay' : 'split'),
      write: value => (value === 'overlay' ? 'overlay' : 'split'),
    },
  })

  const savedSplitWidth = useStorage<number>(splitWidthKey, COPILOT_SPLIT_DEFAULT, undefined, {
    serializer: {
      read: value => {
        const parsed = Number(value)
        return parsed > 0 && Number.isFinite(parsed) ? parsed : COPILOT_SPLIT_DEFAULT
      },
      write: value => String(value),
    },
  })

  const preferredSplitWidth = ref(savedSplitWidth.value)
  watch(savedSplitWidth, width => {
    if (!copilotResizing.value) preferredSplitWidth.value = width
  })

  return { copilotDisplayMode, savedSplitWidth, preferredSplitWidth }
})!

// 展示方式属于本机界面偏好，分栏和浮层共享同一设置。
export const copilotDisplayMode = persisted.copilotDisplayMode
export const copilotOverlay = computed(() => copilotDisplayMode.value === 'overlay')

// 浮窗位置在页面切换和关闭后保留，并限制在当前窗口内。
const viewport = ref({
  width: typeof window !== 'undefined' ? window.innerWidth : 1280,
  height: typeof window !== 'undefined' ? window.innerHeight : 800,
})
const preferredSplitWidth = persisted.preferredSplitWidth
export const copilotSplitMaxWidth = computed(() => splitMaxWidth(viewport.value.width))
export const copilotSplitWidth = computed(() => clampSplitWidth(preferredSplitWidth.value, viewport.value.width))

export function setCopilotSplitWidth(width: number) {
  preferredSplitWidth.value = clampSplitWidth(width, viewport.value.width)
}

export function saveCopilotSplitWidth() {
  persisted.savedSplitWidth.value = preferredSplitWidth.value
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
  if (typeof window === 'undefined') return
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
  return {
    position: 'fixed' as const,
    left: x + 'px',
    top: y + 'px',
    right: 'auto',
    bottom: 'auto',
    width: width + 'px',
    height: height + 'px',
    zIndex: 1002,
  }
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

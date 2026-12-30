import { computed } from 'vue'
import { useToggleTheme } from 'theme-transition'
import 'theme-transition/css'
import {
  LEGACY_THEME_STORAGE_KEY,
  applyPreferencesToDocument,
  resolvedTheme,
  themeMode,
  type ResolvedTheme,
} from './preferences'

export type ColorTheme = ResolvedTheme

// 主题状态由全局偏好系统统一持久化，兼容原有 dark/light 读写接口。
export const colorTheme = computed<ColorTheme>({
  get: () => resolvedTheme.value,
  set: mode => {
    themeMode.value = mode
  },
})

export function applyColorTheme(mode: ColorTheme, persist = true) {
  if (persist) {
    themeMode.value = mode
    applyPreferencesToDocument()
    return
  }
  if (typeof document === 'undefined') return
  const root = document.documentElement
  const changed = root.dataset.theme !== mode
  root.dataset.theme = mode
  root.classList.toggle('theme-dark', mode === 'dark')
  root.classList.toggle('theme-light', mode === 'light')
  if (changed && typeof window !== 'undefined') {
    window.dispatchEvent(new Event('resize'))
  }
}

// 开源库 theme-transition 封装 View Transitions API：使用缓慢淡入淡出，不支持或减少动态效果时自动退回瞬时切换。
const { toggleTheme } = useToggleTheme({
  preset: 'fade',
  duration: 800,
  easing: 'ease-in-out',
  isCurrentDark: () => colorTheme.value === 'dark',
  toggle: () => applyColorTheme(colorTheme.value === 'dark' ? 'light' : 'dark'),
  // 键盘触发时点击坐标为 (0,0)，库会退回瞬时切换，这里改用视口中上方作为淡入淡出起点。
  fallbackCoordinates: () => ({ x: innerWidth / 2, y: 0 }),
})

export function toggleColorTheme(event?: { clientX: number; clientY: number }) {
  const hasPointer = Boolean(event && (event.clientX || event.clientY))
  void toggleTheme(hasPointer ? event : undefined)
}

export function syncStoredTheme(event: StorageEvent) {
  if (event.key === LEGACY_THEME_STORAGE_KEY && (event.newValue === 'light' || event.newValue === 'dark')) {
    themeMode.value = event.newValue
    applyPreferencesToDocument()
  }
}

import { ref } from 'vue'
import { useToggleTheme } from 'theme-transition'
import 'theme-transition/css'

export type ColorTheme = 'dark' | 'light'
const storageKey = 'firet-theme'

// 主题偏好保存在本机，所有页面共用同一状态。
function readTheme(): ColorTheme {
  try { return localStorage.getItem(storageKey) === 'light' ? 'light' : 'dark' }
  catch { return 'dark' }
}
export const colorTheme = ref<ColorTheme>(readTheme())

export function applyColorTheme(mode: ColorTheme, persist = true) {
  const root = document.documentElement
  const changed = root.dataset.theme !== mode
  colorTheme.value = mode
  root.dataset.theme = mode
  root.classList.toggle('theme-dark', mode === 'dark')
  root.classList.toggle('theme-light', mode === 'light')
  if (persist) {
    try { localStorage.setItem(storageKey, mode) } catch { /* 存储不可用时仍可切换主题。 */ }
  }
  if (changed) window.dispatchEvent(new Event('resize'))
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
  if (event.key === storageKey) applyColorTheme(event.newValue === 'light' ? 'light' : 'dark', false)
}

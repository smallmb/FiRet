import { computed, effectScope, watch } from 'vue'
import { usePreferredDark, useStorage } from '@vueuse/core'

export type ThemeMode = 'dark' | 'light' | 'system'
export type ResolvedTheme = 'dark' | 'light'
export type PriceColorScheme = 'cn' | 'intl'
export type HeaderStyle = 'solid' | 'glass'
export type UiDensity = 'comfortable' | 'compact'
export type DefaultMarket = 'CN' | 'HKEX'
export type HomeScene = 'sharks' | 'nexus'

export interface UserPreferences {
  themeMode: ThemeMode
  priceColorScheme: PriceColorScheme
  headerStyle: HeaderStyle
  tabularNums: boolean
  quoteFlash: boolean
  reducedMotion: boolean
  uiDensity: UiDensity
  defaultMarket: DefaultMarket
  homeScene: HomeScene
}

export const PREFERENCES_STORAGE_KEY = 'firet-preferences'
export const LEGACY_THEME_STORAGE_KEY = 'firet-theme'
export const PREFERENCES_CHANGE_EVENT = 'firet:preferences-change'

export const DEFAULT_PREFERENCES: Readonly<UserPreferences> = Object.freeze({
  themeMode: 'dark',
  priceColorScheme: 'cn',
  headerStyle: 'solid',
  tabularNums: true,
  quoteFlash: true,
  reducedMotion: false,
  uiDensity: 'comfortable',
  defaultMarket: 'CN',
  homeScene: 'sharks',
})

export const PRICE_COLORS: Readonly<Record<PriceColorScheme, { up: string; down: string }>> = Object.freeze({
  cn: { up: '#f23645', down: '#089981' },
  intl: { up: '#089981', down: '#f23645' },
})

const THEME_MODES = new Set<ThemeMode>(['dark', 'light', 'system'])
const PRICE_SCHEMES = new Set<PriceColorScheme>(['cn', 'intl'])
const HEADER_STYLES = new Set<HeaderStyle>(['solid', 'glass'])
const UI_DENSITIES = new Set<UiDensity>(['comfortable', 'compact'])
const DEFAULT_MARKETS = new Set<DefaultMarket>(['CN', 'HKEX'])
const HOME_SCENES = new Set<HomeScene>(['sharks', 'nexus'])

function getRuntimeWindow(): Window | undefined {
  return typeof window !== 'undefined' ? window : undefined
}

function getBrowserStorage(): Storage | undefined {
  try {
    return typeof window !== 'undefined' ? window.localStorage : undefined
  } catch {
    return undefined
  }
}

function readLegacyThemeMode(): ThemeMode | null {
  try {
    const legacy = getBrowserStorage()?.getItem(LEGACY_THEME_STORAGE_KEY)
    return legacy === 'light' || legacy === 'dark' ? legacy : null
  } catch {
    return null
  }
}

function createInitialPreferences(): UserPreferences {
  const legacyTheme = readLegacyThemeMode()
  return {
    ...DEFAULT_PREFERENCES,
    ...(legacyTheme ? { themeMode: legacyTheme } : {}),
  }
}

function sanitizePreferences(
  stored: Partial<UserPreferences> | null | undefined,
  defaults: UserPreferences,
): UserPreferences {
  const input = stored && typeof stored === 'object' ? stored : {}
  return {
    themeMode: THEME_MODES.has(input.themeMode as ThemeMode)
      ? (input.themeMode as ThemeMode)
      : defaults.themeMode,
    priceColorScheme: PRICE_SCHEMES.has(input.priceColorScheme as PriceColorScheme)
      ? (input.priceColorScheme as PriceColorScheme)
      : defaults.priceColorScheme,
    headerStyle: HEADER_STYLES.has(input.headerStyle as HeaderStyle)
      ? (input.headerStyle as HeaderStyle)
      : defaults.headerStyle,
    tabularNums: typeof input.tabularNums === 'boolean' ? input.tabularNums : defaults.tabularNums,
    quoteFlash: typeof input.quoteFlash === 'boolean' ? input.quoteFlash : defaults.quoteFlash,
    reducedMotion: typeof input.reducedMotion === 'boolean' ? input.reducedMotion : defaults.reducedMotion,
    uiDensity: UI_DENSITIES.has(input.uiDensity as UiDensity)
      ? (input.uiDensity as UiDensity)
      : defaults.uiDensity,
    defaultMarket: DEFAULT_MARKETS.has(input.defaultMarket as DefaultMarket)
      ? (input.defaultMarket as DefaultMarket)
      : defaults.defaultMarket,
    homeScene: HOME_SCENES.has(input.homeScene as HomeScene)
      ? (input.homeScene as HomeScene)
      : defaults.homeScene,
  }
}

// 使用独立 effectScope 持有全站偏好状态，避免因任意组件卸载导致响应式监听失效。
const preferencesScope = effectScope(true)

const state = preferencesScope.run(() => {
  const runtimeWindow = getRuntimeWindow()
  const preferredDark = usePreferredDark({ window: runtimeWindow })
  const preferences = useStorage<UserPreferences>(
    PREFERENCES_STORAGE_KEY,
    createInitialPreferences,
    getBrowserStorage(),
    {
      window: runtimeWindow,
      mergeDefaults: sanitizePreferences,
    },
  )

  const resolvedTheme = computed<ResolvedTheme>(() => {
    if (preferences.value.themeMode === 'system') {
      return preferredDark.value ? 'dark' : 'light'
    }
    return preferences.value.themeMode
  })

  const themeMode = computed<ThemeMode>({
    get: () => preferences.value.themeMode,
    set: value => {
      preferences.value.themeMode = THEME_MODES.has(value) ? value : DEFAULT_PREFERENCES.themeMode
    },
  })

  const priceColorScheme = computed<PriceColorScheme>({
    get: () => preferences.value.priceColorScheme,
    set: value => {
      preferences.value.priceColorScheme = PRICE_SCHEMES.has(value)
        ? value
        : DEFAULT_PREFERENCES.priceColorScheme
    },
  })

  const headerStyle = computed<HeaderStyle>({
    get: () => preferences.value.headerStyle,
    set: value => {
      preferences.value.headerStyle = HEADER_STYLES.has(value)
        ? value
        : DEFAULT_PREFERENCES.headerStyle
    },
  })

  const tabularNums = computed<boolean>({
    get: () => preferences.value.tabularNums,
    set: value => {
      preferences.value.tabularNums = Boolean(value)
    },
  })

  const quoteFlash = computed<boolean>({
    get: () => preferences.value.quoteFlash,
    set: value => {
      preferences.value.quoteFlash = Boolean(value)
    },
  })

  const reducedMotion = computed<boolean>({
    get: () => preferences.value.reducedMotion,
    set: value => {
      preferences.value.reducedMotion = Boolean(value)
    },
  })

  const uiDensity = computed<UiDensity>({
    get: () => preferences.value.uiDensity,
    set: value => {
      preferences.value.uiDensity = UI_DENSITIES.has(value) ? value : DEFAULT_PREFERENCES.uiDensity
    },
  })

  const defaultMarket = computed<DefaultMarket>({
    get: () => preferences.value.defaultMarket,
    set: value => {
      preferences.value.defaultMarket = DEFAULT_MARKETS.has(value)
        ? value
        : DEFAULT_PREFERENCES.defaultMarket
    },
  })

  const homeScene = computed<HomeScene>({
    get: () => preferences.value.homeScene,
    set: value => {
      preferences.value.homeScene = HOME_SCENES.has(value)
        ? value
        : DEFAULT_PREFERENCES.homeScene
    },
  })

  return {
    preferredDark,
    preferences,
    resolvedTheme,
    themeMode,
    priceColorScheme,
    headerStyle,
    tabularNums,
    quoteFlash,
    reducedMotion,
    uiDensity,
    defaultMarket,
    homeScene,
  }
})!

export const preferredDark = state.preferredDark
export const preferences = state.preferences
export const resolvedTheme = state.resolvedTheme
export const themeMode = state.themeMode
export const priceColorScheme = state.priceColorScheme
export const headerStyle = state.headerStyle
export const tabularNums = state.tabularNums
export const quoteFlash = state.quoteFlash
export const reducedMotion = state.reducedMotion
export const uiDensity = state.uiDensity
export const defaultMarket = state.defaultMarket
export const homeScene = state.homeScene

export function applyPreferencesToDocument(): void {
  if (typeof document === 'undefined') return
  const root = document.documentElement
  const prefs = preferences.value
  const theme = resolvedTheme.value
  const colors = PRICE_COLORS[prefs.priceColorScheme] ?? PRICE_COLORS.cn
  const themeChanged = root.dataset.theme !== theme

  root.dataset.theme = theme
  root.classList.toggle('theme-dark', theme === 'dark')
  root.classList.toggle('theme-light', theme === 'light')

  root.style.setProperty('--color-up', colors.up)
  root.style.setProperty('--color-down', colors.down)
  root.style.setProperty('--region-rise', 'var(--color-up)')
  root.style.setProperty('--region-fall', 'var(--color-down)')
  root.style.setProperty('--stock-rise', 'var(--color-up)')
  root.style.setProperty('--stock-fall', 'var(--color-down)')
  root.style.setProperty('--region-outperform', '#2962ff')
  root.style.setProperty('--region-lag', '#ff9800')

  root.setAttribute('data-price-scheme', prefs.priceColorScheme)
  root.setAttribute('data-header-style', prefs.headerStyle)
  root.setAttribute('data-tabular-nums', String(prefs.tabularNums))
  root.setAttribute('data-quote-flash', String(prefs.quoteFlash))
  root.setAttribute('data-reduced-motion', String(prefs.reducedMotion))
  root.setAttribute('data-density', prefs.uiDensity)

  if (typeof window !== 'undefined') {
    if (themeChanged) window.dispatchEvent(new Event('resize'))
    window.dispatchEvent(new Event(PREFERENCES_CHANGE_EVENT))
  }
}

let initialized = false

export function initPreferences(): void {
  applyPreferencesToDocument()
  if (initialized) return
  initialized = true
  preferencesScope.run(() => {
    watch(
      [preferences, resolvedTheme],
      () => {
        applyPreferencesToDocument()
      },
      { deep: true, flush: 'sync' },
    )
  })
}

export function resetPreferences(): void {
  preferences.value = { ...DEFAULT_PREFERENCES }
  applyPreferencesToDocument()
}

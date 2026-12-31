import { afterEach, describe, expect, it, vi } from 'vitest'

interface MockEnvironment {
  storage: Map<string, string>
  attrs: Map<string, string>
  styles: Map<string, string>
  classes: Set<string>
  dataset: Record<string, string>
  events: string[]
  setSystemDark: (matches: boolean) => void
}

function setupMockBrowser(options: {
  initialStorage?: Record<string, string>
  systemDark?: boolean
} = {}): MockEnvironment {
  const storage = new Map<string, string>(Object.entries(options.initialStorage ?? {}))
  const attrs = new Map<string, string>()
  const styles = new Map<string, string>()
  const classes = new Set<string>()
  const dataset: Record<string, string> = {}
  const events: string[] = []
  let darkMatches = options.systemDark ?? true
  const mediaListeners = new Set<(event: { matches: boolean }) => void>()
  const windowListeners = new Map<string, Set<EventListener>>()

  class MockStorage implements Storage {
    get length() {
      return storage.size
    }
    clear() {
      storage.clear()
    }
    getItem(key: string) {
      return storage.has(key) ? storage.get(key)! : null
    }
    key(index: number) {
      return [...storage.keys()][index] ?? null
    }
    removeItem(key: string) {
      storage.delete(key)
    }
    setItem(key: string, value: string) {
      storage.set(key, String(value))
    }
  }
  const localStorageMock = new MockStorage()

  const documentElement = {
    dataset,
    classList: {
      toggle(name: string, force?: boolean) {
        if (force === undefined) {
          if (classes.has(name)) {
            classes.delete(name)
            return false
          }
          classes.add(name)
          return true
        }
        if (force) classes.add(name)
        else classes.delete(name)
        return force
      },
      contains(name: string) {
        return classes.has(name)
      },
    },
    style: {
      setProperty(name: string, value: string) {
        styles.set(name, value)
      },
      getPropertyValue(name: string) {
        return styles.get(name) ?? ''
      },
    },
    setAttribute(name: string, value: string) {
      attrs.set(name, String(value))
    },
    getAttribute(name: string) {
      return attrs.get(name) ?? null
    },
  }

  const windowMock = {
    localStorage: localStorageMock,
    matchMedia(query: string) {
      return {
        media: query,
        get matches() {
          return query.includes('dark') ? darkMatches : !darkMatches
        },
        addEventListener(_type: string, listener: (event: { matches: boolean }) => void) {
          mediaListeners.add(listener)
        },
        removeEventListener(_type: string, listener: (event: { matches: boolean }) => void) {
          mediaListeners.delete(listener)
        },
      }
    },
    addEventListener(type: string, listener: EventListener) {
      if (!windowListeners.has(type)) windowListeners.set(type, new Set())
      windowListeners.get(type)!.add(listener)
    },
    removeEventListener(type: string, listener: EventListener) {
      windowListeners.get(type)?.delete(listener)
    },
    dispatchEvent(event: Event) {
      events.push(event.type)
      windowListeners.get(event.type)?.forEach(listener => listener(event))
      return true
    },
  }

  class MockStorageEvent extends Event {
    key: string | null
    oldValue: string | null
    newValue: string | null
    storageArea: Storage | null
    constructor(type: string, init?: { key?: string | null; oldValue?: string | null; newValue?: string | null; storageArea?: Storage | null }) {
      super(type)
      this.key = init?.key ?? null
      this.oldValue = init?.oldValue ?? null
      this.newValue = init?.newValue ?? null
      this.storageArea = init?.storageArea ?? null
    }
  }

  vi.stubGlobal('Storage', MockStorage)
  vi.stubGlobal('StorageEvent', MockStorageEvent)
  vi.stubGlobal('localStorage', localStorageMock)
  vi.stubGlobal('window', windowMock)
  vi.stubGlobal('document', {
    documentElement,
    createElement: () => ({ style: {}, setAttribute() {} }),
  })

  return {
    storage,
    attrs,
    styles,
    classes,
    dataset,
    events,
    setSystemDark(matches: boolean) {
      darkMatches = matches
      mediaListeners.forEach(listener => listener({ matches }))
    },
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.resetModules()
})

describe('全局界面偏好设置 (preferences)', () => {
  it('初始化默认值并正确应用到 documentElement', async () => {
    const env = setupMockBrowser()
    const mod = await import('./preferences')

    expect(mod.preferences.value).toEqual({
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

    mod.initPreferences()

    expect(env.dataset.theme).toBe('dark')
    expect(env.classes.has('theme-dark')).toBe(true)
    expect(env.classes.has('theme-light')).toBe(false)
    expect(env.styles.get('--color-up')).toBe('#f23645')
    expect(env.styles.get('--color-down')).toBe('#089981')
    expect(env.styles.get('--region-rise')).toBe('var(--color-up)')
    expect(env.styles.get('--region-fall')).toBe('var(--color-down)')
    expect(env.styles.get('--region-outperform')).toBe('#2962ff')
    expect(env.styles.get('--region-lag')).toBe('#ff9800')
    expect(env.attrs.get('data-price-scheme')).toBe('cn')
    expect(env.attrs.get('data-header-style')).toBe('solid')
    expect(env.attrs.get('data-tabular-nums')).toBe('true')
    expect(env.attrs.get('data-quote-flash')).toBe('true')
    expect(env.attrs.get('data-reduced-motion')).toBe('false')
    expect(env.attrs.get('data-density')).toBe('comfortable')
    expect(env.events).toContain('firet:preferences-change')
  })

  it('从旧版 firet-theme 存储键无缝迁移主题偏好', async () => {
    setupMockBrowser({ initialStorage: { 'firet-theme': 'light' } })
    const mod = await import('./preferences')

    expect(mod.themeMode.value).toBe('light')
    expect(mod.resolvedTheme.value).toBe('light')
  })

  it('切换涨跌配色 cn / intl 时同步更新 CSS 变量、属性并派发变更事件', async () => {
    const env = setupMockBrowser()
    const mod = await import('./preferences')
    mod.initPreferences()
    env.events.length = 0

    mod.priceColorScheme.value = 'intl'
    expect(env.styles.get('--color-up')).toBe('#089981')
    expect(env.styles.get('--color-down')).toBe('#f23645')
    expect(env.attrs.get('data-price-scheme')).toBe('intl')
    expect(env.events).toContain('firet:preferences-change')

    env.events.length = 0
    mod.priceColorScheme.value = 'cn'
    expect(env.styles.get('--color-up')).toBe('#f23645')
    expect(env.styles.get('--color-down')).toBe('#089981')
    expect(env.attrs.get('data-price-scheme')).toBe('cn')
    expect(env.events).toContain('firet:preferences-change')
  })

  it('支持 dark / light / system 主题模式，并在系统模式响应 prefers-color-scheme 变化', async () => {
    const env = setupMockBrowser({ systemDark: false })
    const mod = await import('./preferences')
    mod.initPreferences()

    expect(mod.resolvedTheme.value).toBe('dark')
    expect(env.dataset.theme).toBe('dark')

    mod.themeMode.value = 'light'
    expect(mod.resolvedTheme.value).toBe('light')
    expect(env.dataset.theme).toBe('light')
    expect(env.classes.has('theme-light')).toBe(true)
    expect(env.classes.has('theme-dark')).toBe(false)

    mod.themeMode.value = 'system'
    expect(mod.resolvedTheme.value).toBe('light')
    expect(env.dataset.theme).toBe('light')

    env.events.length = 0
    env.setSystemDark(true)
    expect(mod.resolvedTheme.value).toBe('dark')
    expect(env.dataset.theme).toBe('dark')
    expect(env.classes.has('theme-dark')).toBe(true)
    expect(env.events).toContain('resize')
    expect(env.events).toContain('firet:preferences-change')
  })

  it('切换 headerStyle、tabularNums、uiDensity 与 defaultMarket 并支持 resetPreferences()', async () => {
    const env = setupMockBrowser()
    const mod = await import('./preferences')
    mod.initPreferences()

    mod.headerStyle.value = 'glass'
    mod.tabularNums.value = false
    mod.quoteFlash.value = false
    mod.reducedMotion.value = true
    mod.uiDensity.value = 'compact'
    mod.defaultMarket.value = 'HKEX'
    mod.homeScene.value = 'nexus'
    mod.priceColorScheme.value = 'intl'
    mod.themeMode.value = 'light'

    expect(env.attrs.get('data-header-style')).toBe('glass')
    expect(env.attrs.get('data-tabular-nums')).toBe('false')
    expect(env.attrs.get('data-quote-flash')).toBe('false')
    expect(env.attrs.get('data-reduced-motion')).toBe('true')
    expect(env.attrs.get('data-density')).toBe('compact')
    expect(mod.defaultMarket.value).toBe('HKEX')
    expect(mod.homeScene.value).toBe('nexus')

    mod.resetPreferences()

    expect(mod.preferences.value).toEqual(mod.DEFAULT_PREFERENCES)
    expect(env.dataset.theme).toBe('dark')
    expect(env.styles.get('--color-up')).toBe('#f23645')
    expect(env.styles.get('--color-down')).toBe('#089981')
    expect(env.attrs.get('data-price-scheme')).toBe('cn')
    expect(env.attrs.get('data-header-style')).toBe('solid')
    expect(env.attrs.get('data-tabular-nums')).toBe('true')
    expect(env.attrs.get('data-quote-flash')).toBe('true')
    expect(env.attrs.get('data-reduced-motion')).toBe('false')
    expect(env.attrs.get('data-density')).toBe('comfortable')
  })

  it('对异常或残缺的本地存储字段自动回退到合法默认值', async () => {
    setupMockBrowser({
      initialStorage: {
        'firet-preferences': JSON.stringify({
          themeMode: 'invalid',
          priceColorScheme: 'intl',
          tabularNums: 'not-a-bool',
          homeScene: 'unknown-scene',
        }),
      },
    })
    const mod = await import('./preferences')

    expect(mod.preferences.value).toEqual({
      themeMode: 'dark',
      priceColorScheme: 'intl',
      headerStyle: 'solid',
      tabularNums: true,
      quoteFlash: true,
      reducedMotion: false,
      uiDensity: 'comfortable',
      defaultMarket: 'CN',
      homeScene: 'sharks',
    })
  })
})

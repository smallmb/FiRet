import { onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { requestRaw } from '../../platform/http'

type Meta = {
  symbol: string
  status: 'ok' | 'empty' | 'unavailable' | 'unsupported'
  source?: string
  source_url?: string
  fetched_at?: string
}
export type EmployeePeriod = {
  period: string; count: number; change: number | null; change_percent: number | null
}
export type RatingMonth = { month: string; counts: Record<string,number>; total: number }
interface Sections {
  segments: { items?: { period: string; group: string; name: string; income: number }[] }
  filings: { items?: { title: string; date: string; category: string; url: string }[] }
  'employee-history': { items?: EmployeePeriod[] }
  employees: { employee_count?: number | null }
  'analyst-ratings': { method?: 'monthly'; months?: RatingMonth[]; counts?: Record<string, number> }
  'eps-estimates': { items?: { year: string; count: number; low: number; high: number; mean: number }[] }
}

// 独立请求避免研报源超时阻塞行情首屏。切换证券时取消旧请求并清空结果。
export function useStockResearch<K extends keyof Sections>(symbol: () => string, section: K) {
  type Result = Meta & Sections[K]
  const result = shallowRef<Result>()
  const busy = ref(false)
  const error = ref(false)
  let current: AbortController | undefined

  async function load() {
    current?.abort()
    current = new AbortController()
    const { signal } = current
    const code = symbol()
    busy.value = true
    error.value = false
    result.value = undefined
    try {
      const { data } = await requestRaw<Result>({
        url: '/stocks/' + encodeURIComponent(code) + '/research/' + section,
        signal, timeout: 20000,
      })
      if (signal.aborted) return
      if (data.symbol !== code || data.status === 'unavailable') error.value = true
      else result.value = data
    } catch (err) {
      if (!signal.aborted) {
        console.warn('[useStockResearch] Failed to load research section:', section, err)
        error.value = true
      }
    } finally {
      if (!signal.aborted) busy.value = false
    }
  }
  watch(symbol, load, { immediate: true })
  onBeforeUnmount(() => current?.abort())
  return { result, busy, error, load }
}

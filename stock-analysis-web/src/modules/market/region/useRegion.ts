import { defineStore } from 'pinia'
import { onMounted, onBeforeUnmount, ref, shallowRef } from 'vue'
import { isAxiosError } from 'axios'
import { queries, type Region } from './api'

// 各区块独立请求，切走市场时只取消在途请求、保留已加载缓存，回切即可秒出并静默刷新。
export function resource<T>(load: (market: Region, signal: AbortSignal) => Promise<T>) {
  const data = shallowRef<T>()
  const error = ref('')
  const busy = ref(true)
  let updatedAt = 0
  let controller: AbortController | undefined

  async function refresh(market: Region) {
    if (controller) return
    controller = new AbortController()
    const { signal } = controller
    busy.value = true
    try {
      const result = await load(market, signal)
      if (signal.aborted) return
      data.value = result
      updatedAt = Date.now()
      error.value = ''
    } catch (cause) {
      if (!signal.aborted) {
        error.value = isAxiosError(cause) && [401, 403].includes(cause.response?.status ?? 0)
          ? '暂无访问权限'
          : data.value != null && (!Array.isArray(data.value) || data.value.length > 0)
            ? '刷新失败，显示上次结果' : '加载失败'
      }
    } finally {
      if (!signal.aborted) {
        busy.value = false
        controller = undefined
      }
    }
  }

  function isStale(maxAgeMs: number): boolean {
    return data.value == null || Date.now() - updatedAt > maxAgeMs
  }

  function prepare() {
    if (data.value == null && !error.value) busy.value = true
  }

  function abort() {
    controller?.abort()
    controller = undefined
    busy.value = false
  }

  function clear() {
    abort()
    data.value = undefined
    updatedAt = 0
    error.value = ''
  }

  return { data, busy, error, refresh, isStale, prepare, abort, clear }
}

function createMarketBucket() {
  return {
    trends: resource(queries.trends),
    movers: resource(queries.movers),
    listings: resource(queries.listings),
    breadth: resource(queries.breadth),
    calendar: resource(queries.calendar),
    macro: resource(queries.macro),
  }
}

const useRegionStore = defineStore('market-region', () => ({
  CN: createMarketBucket(),
  HKEX: createMarketBucket(),
}))

const STATIC_CACHE_TTL_MS = 5 * 60 * 1000

export function useRegion(market: Region) {
  const store = useRegionStore()
  const bucket = store[market]
  const live = [bucket.trends, bucket.movers, bucket.breadth]
  const staticBlocks = [bucket.calendar, bucket.listings, bucket.macro]
  const all = [...live, ...staticBlocks]
  let timer: number

  // 首帧尚未命中缓存的区块立即进入骨架占位，避免挂载前短暂闪现“暂无数据”。
  all.forEach(item => item.prepare())

  function refreshLive() {
    if (!document.hidden) live.forEach(item => void item.refresh(market))
  }

  onMounted(() => {
    live.forEach(item => void item.refresh(market))
    staticBlocks.forEach(item => {
      if (item.isStale(STATIC_CACHE_TTL_MS)) void item.refresh(market)
    })
    timer = window.setInterval(refreshLive, 20_000)
    document.addEventListener('visibilitychange', refreshLive)
  })

  onBeforeUnmount(() => {
    window.clearInterval(timer)
    document.removeEventListener('visibilitychange', refreshLive)
    all.forEach(item => item.abort())
  })

  return bucket
}

import { defineStore } from 'pinia'
import { onMounted, onBeforeUnmount, ref, shallowRef } from 'vue'
import { isAxiosError } from 'axios'
import { queries, type Region } from './api'

// 各区块独立请求，退出页面时取消，失败刷新保留上一次同地区结果。
function resource<T>(load: (market: Region, signal: AbortSignal) => Promise<T>) {
  const data = shallowRef<T>()
  const error = ref('')
  const busy = ref(false)
  let controller: AbortController | undefined
  async function refresh(market: Region) {
    if (controller) return
    controller = new AbortController()
    const { signal } = controller
    busy.value = true
    try {
      const result = await load(market, signal)
      if (signal.aborted) return
      if (result == null) throw new Error()
      data.value = result
      error.value = ''
    } catch (cause) {
      if (!signal.aborted) error.value = isAxiosError(cause) && [401,403].includes(cause.response?.status ?? 0)
        ? '暂无访问权限' : data.value ? '刷新失败，显示上次结果' : '加载失败'
    } finally {
      if (!signal.aborted) {
        busy.value = false
        controller = undefined
      }
    }
  }
  function clear() {
    controller?.abort()
    controller = undefined
    data.value = undefined
    error.value = ''
    busy.value = false
  }
  return { data, busy, error, refresh, clear }
}

const useRegionStore = defineStore('market-region', () => ({
  trends: resource(queries.trends), movers: resource(queries.movers),
  listings: resource(queries.listings),
  breadth: resource(queries.breadth), calendar: resource(queries.calendar), macro: resource(queries.macro),
}))

export function useRegion(market: Region) {
  const store = useRegionStore()
  const live = [store.trends, store.movers, store.breadth]
  const all = [...live, store.calendar, store.listings, store.macro]
  let timer: number
  function refresh() {
    if (!document.hidden) live.forEach(item => void item.refresh(market))
  }
  onMounted(() => {
    all.forEach(item => void item.refresh(market))
    timer = window.setInterval(refresh, 20000)
    document.addEventListener('visibilitychange', refresh)
  })
  onBeforeUnmount(() => {
    window.clearInterval(timer)
    document.removeEventListener('visibilitychange', refresh)
    all.forEach(item => item.clear())
  })
  return store
}

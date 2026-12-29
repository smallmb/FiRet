import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { getNews, type NewsPayload } from './api'

// 两个页面共享分页与刷新策略，每次只保留一个在途请求。
export function useNewsFeed() {
  const payload = shallowRef<NewsPayload>()
  const busy = ref(true)
  const error = ref('')
  const now = ref(Date.now())
  let controller: AbortController | undefined
  let timer: ReturnType<typeof setInterval>
  async function load(older = false) {
    if (controller) return
    const previous = payload.value
    const cursor = older ? previous?.items.at(-1)?.id : undefined
    controller = new AbortController()
    busy.value = true
    error.value = ''
    try {
      const { payload: page } = await getNews(controller.signal, cursor)
      if (controller.signal.aborted) return
      if (!previous || page.source !== previous.source) payload.value = page
      else {
        // 刷新时保留已翻阅的历史，同编号文章优先采用新内容。
        const rows = older ? [...previous.items, ...page.items] : [...page.items, ...previous.items]
        const byId = new Map(rows.map(item => [item.id, item]))
        page.items.forEach(item => byId.set(item.id, item))
        payload.value = { ...(older ? previous : page), items: [...byId.values()],
          has_more: older ? page.has_more : previous.has_more || page.has_more }
      }
    } catch {
      if (!controller.signal.aborted) error.value = older ? '历史新闻加载失败' : '新闻暂不可用'
    } finally {
      busy.value = false
      controller = undefined
    }
  }
  function refresh() {
    if (document.hidden) return
    now.value = Date.now()
    void load()
  }
  onMounted(() => {
    void load()
    timer = setInterval(refresh, 30_000)
    document.addEventListener('visibilitychange', refresh)
  })
  onBeforeUnmount(() => {
    clearInterval(timer)
    controller?.abort()
    document.removeEventListener('visibilitychange', refresh)
  })
  return { payload, busy, error, now, load }
}

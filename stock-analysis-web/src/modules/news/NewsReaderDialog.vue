<script setup lang="ts">

import { computed, nextTick, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { DialogClose, DialogContent, DialogPortal, DialogRoot, DialogTitle, Primitive } from 'reka-ui'
import { ChevronLeft, ChevronRight, X } from '@lucide/vue'
import { getNewsArticle } from './api'
import type { ReaderNewsItem } from './reader-types'
import { getPageArticle } from '../stocks/stock-page-api'
import NewsArticle from './NewsArticle.vue'

// 新闻流已有 article 表示分栏预览，允许全屏阅读器使用独立的路由参数。
const props = withDefaults(defineProps<{
  id: string
  items: ReaderNewsItem[]
  symbol?: string
  queryKey?: 'article' | 'reader'
}>(), { queryKey: 'article' })
const route = useRoute()
const router = useRouter()
const item = shallowRef<ReaderNewsItem>()
const failed = ref(false)
const retry = ref(0)
const feedback = ref('')
const body = ref<HTMLElement>()
let timer: ReturnType<typeof setTimeout> | undefined
// 打开时锁定本组文章顺序，后台刷新列表时不会改变上一篇和下一篇。
const sequence = shallowRef<ReaderNewsItem[]>([])
watch(() => props.items, rows => {
  if (!sequence.value.length && rows.some(row=>row.id===props.id)) sequence.value = [...rows]
}, { immediate:true })
const position = computed(()=>sequence.value.findIndex(row=>row.id===props.id))
const previous = computed(()=>sequence.value[position.value-1])
const next = computed(()=>position.value<0 ? undefined : sequence.value[position.value+1])

watch([()=>props.id,retry], async ([id],_,cleanup)=>{
  const controller = new AbortController()
  cleanup(()=>controller.abort())
  failed.value = false
  feedback.value = ''
  item.value = sequence.value.find(row=>row.id===id)
  await nextTick()
  body.value?.scrollTo({top:0,behavior:'instant'})
  if (item.value || controller.signal.aborted) return
  try {
    // 分享链接独立加载，证券新闻必须通过该证券的关联校验。
    if (!/^rss-\d+$/.test(id)) throw new Error('新闻编号无效')
    const {signal} = controller
    const row = props.symbol ? (await getPageArticle(props.symbol,id.slice(4),signal)).item : await getNewsArticle(id,signal)
    if (row.id !== id) throw new Error('新闻编号不一致')
    if (!signal.aborted) item.value = {...row,headline_only:'headline_only' in row ? row.headline_only : !row.summary}
  } catch {
    if (!controller.signal.aborted) failed.value = true
  }
}, { immediate:true })

function select(row?:ReaderNewsItem) {
  if (row) void router.replace({query:{...route.query,[props.queryKey]:row.id},hash:route.hash})
}
function close() {
  if (window.history.state?.newsReturn === route.path) {
    router.back()
    return
  }
  const query = { ...route.query }
  delete query[props.queryKey]
  if (props.queryKey === 'article') delete query.group
  void router.replace({query,hash:route.hash})
}
function keys(event:KeyboardEvent) {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
  if (event.key==='ArrowLeft' || event.key==='ArrowRight') {
    event.preventDefault()
    select(event.key==='ArrowLeft'?previous.value:next.value)
  }
}
async function copy() {
  try { await navigator.clipboard.writeText(location.href); feedback.value='链接已复制' }
  catch { feedback.value='请复制地址栏链接' }
  clearTimeout(timer)
  timer=setTimeout(()=>{feedback.value=''},2200)
}
onBeforeUnmount(()=>clearTimeout(timer))
</script>

<template>
  <DialogRoot :open="true" @update:open="open=>{if(!open)close()}">
    <DialogPortal>
      <DialogContent :aria-describedby="undefined" class="region-view fixed inset-0 z-[9000] bg-surface font-sans text-subtle" @keydown="keys">
        <DialogTitle class="sr-only">{{ item?.title || '新闻详情' }}</DialogTitle>
        <DialogClose aria-label="关闭新闻" class="absolute top-3 right-4 z-10 grid size-10 place-items-center rounded-lg border-0 bg-surface text-subtle hover:bg-hovered hover:text-ink">
          <X :size="28" :stroke-width="1.4"/>
        </DialogClose>
        <Primitive :data-cursor-hint="row?.title" :aria-description="row?.title" v-for="(row,i) in [previous,next]" :key="i" as="button" :disabled="!row" :aria-label="i?'下一篇':'上一篇'"
 :class="i?'left-14 md:right-5 md:left-auto':'left-3 md:left-5'"
          class="absolute top-3 z-10 grid size-10 place-items-center rounded-full border-0 bg-surface text-subtle hover:bg-hovered hover:text-ink disabled:invisible md:top-1/2 md:-translate-y-1/2"
          @click="select(row)">
          <component :is="i?ChevronRight:ChevronLeft" :size="22"/>
        </Primitive>
        <div ref="body" class="h-full overflow-y-auto overscroll-contain pt-20 pb-16 md:px-16 md:pt-[120px]">
          <NewsArticle v-if="item" :key="item.id" :item="item" fullscreen @copy="copy"
            @symbol="code=>router.push('/symbols/'+code.replace(':','-')+'/')"/>
          <p v-else-if="failed" class="mx-auto max-w-[680px] text-center" role="alert">文章不存在或暂不可用
            <Primitive as="button" class="rounded-lg border-0 bg-transparent p-2 text-focus hover:bg-hovered" @click="retry++">重试</Primitive>
          </p>
          <p v-else role="status" class="text-center">正在读取新闻…</p>
        </div>
        <span v-if="feedback" role="status" class="absolute bottom-6 left-1/2 -translate-x-1/2 rounded-lg bg-hovered px-4 py-3">{{ feedback }}</span>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>

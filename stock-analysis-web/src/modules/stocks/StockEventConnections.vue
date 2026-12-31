<script setup lang="ts">
import { ref, watch } from 'vue'
import { ExternalLink } from '@lucide/vue'
import { Primitive } from 'reka-ui'
import { requestRaw } from '../../platform/http'

type Edge = {
  name:string; symbol:string; role:string; evidence:string; impact:string|null
  supplier:string|null; customer:string|null
  article_id:string; title:string; source:string; url:string; published:string
}
type Connections = { current:Edge[]; historical:Edge[] }
const props = defineProps<{ symbol:string; eventId:string; cutoff:string }>()
const connections = ref<Connections>()
const failed = ref(false)
const busy = ref(false)
const retry = ref(0)

watch(() => [props.symbol, props.eventId, props.cutoff, retry.value], async (next, prev, cleanup) => {
  // 取消旧请求，换股时清空旧公司证据；同股切换事件时保留原内容过渡，避免闪烁。
  const controller = new AbortController()
  cleanup(() => controller.abort())
  busy.value = true
  failed.value = false
  if (prev && prev[0] !== next[0]) connections.value = undefined
  try {
    const { data } = await requestRaw<Connections>({
      url: '/stocks/' + encodeURIComponent(props.symbol) + '/events/' + props.eventId + '/connections',
      params: { as_of: props.cutoff }, signal: controller.signal,
    })
    if (!controller.signal.aborted) connections.value = data
  } catch (err) {
    if (!controller.signal.aborted) {
      console.warn('[StockEventConnections] Failed to load event connections:', err)
      failed.value = true
    }
  } finally {
    if (!controller.signal.aborted) busy.value = false
  }
}, { immediate:true })

const date = (value:string) => new Date(value).toLocaleDateString('zh-CN', { timeZone:'Asia/Shanghai' })
const safe = (url:string) => /^https?:\/\//i.test(url)
</script>

<template>
  <section class="mt-6 border-t border-subtle/20 pt-4 transition-opacity duration-150" :class="{ 'opacity-70': busy && connections }" aria-label="跨公司事件与产业链" :aria-busy="busy">
    <h3 class="font-semibold">跨公司事件与产业链</h3>
    <p v-if="busy && !connections" class="mt-2 text-sm text-subtle">正在核对关联新闻…</p>
    <Primitive v-else-if="failed && !connections" as="button" class="mt-2 cursor-pointer rounded-full px-3 py-1 text-sm hover:bg-hovered" @click="retry++">
      关联暂不可用，点击重试
    </Primitive>
    <template v-else-if="connections">
      <p v-if="!connections.current.length && !connections.historical.length" class="mt-2 text-sm text-subtle">暂无可核对的跨公司关系</p>
      <template v-for="(rows, key) in connections" :key="key">
        <h4 v-if="rows.length" class="mt-4 text-sm font-semibold">{{ key === 'current' ? '本篇新闻' : '历史披露 · 当前存续待核实' }}</h4>
        <article v-for="edge in rows" :key="edge.symbol" class="border-b border-subtle/20 py-3">
          <div class="flex flex-wrap items-center gap-2 text-sm">
            <RouterLink :to="'/symbols/'+edge.symbol.replace(':','-')+'/news'" class="font-semibold hover:text-focus">{{ edge.name }}</RouterLink>
            <span class="rounded-full bg-hovered px-2 py-1 text-xs">{{ edge.role }}</span>
            <span class="text-subtle">{{ date(edge.published) }} · {{ edge.source }}</span>
          </div>
          <p class="my-2 break-words text-sm leading-6">{{ edge.evidence }}</p>
          <p v-if="edge.supplier" class="my-2 text-sm text-subtle">{{ edge.supplier }} → {{ edge.customer }} · 供货方向</p>
          <p v-if="edge.impact" class="my-2 text-sm leading-6 text-subtle">条件推演 · {{ edge.impact }}</p>
          <a v-if="safe(edge.url)" :href="edge.url" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 text-xs text-focus">查看关系证据 <ExternalLink :size="13" /></a>
        </article>
      </template>
    </template>
  </section>
</template>

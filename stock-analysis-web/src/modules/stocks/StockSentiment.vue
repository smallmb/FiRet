<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { isAxiosError } from 'axios'
import { Primitive, TabsRoot, TabsList, TabsTrigger, TabsContent } from 'reka-ui'
import { ExternalLink, RefreshCw } from '@lucide/vue'
import { requestRaw } from '../../platform/http'
import StockEventConnections from './StockEventConnections.vue'

type Observation = { id:string; published:string; title:string; url:string; source:string; evidence:string; label:string; kind:string }
type Reaction = { day:string; pending:boolean; change:number|null; excess:number|null }
// 批量结果仅展示本次原文的事实，手动复核仍沿用独立的请求和历史对照。
type BatchFact = {
  actor:string; role:string; event_status:string; interpretation:string; reader:string
  strength:string; horizon:string; relevance:string; quote:string; reason:string
}
type StockEvent = Observation & {
  reports:number; history:(Observation & { similarity:number; returns:Reaction[]; base_date:string })[]
  batch?:{ created:string; facts:BatchFact[] } | null
  stage?:string; progress?:(Pick<Observation, 'id'|'published'|'title'|'url'> & {stage:string;match:string;project:string})[]
}
type Distribution = { total:number; valid:number; counts:Record<string,number>; score:number|null }
type Analysis = {
  as_of:string; events:StockEvent[]; scanned:number; truncated:boolean; windows:Distribution[]
  market:{ day:string|null; close:number|null; benchmark:string }
}

const props = defineProps<{ symbol:string }>()
const result = ref<Analysis>()
// 切换事件时回到摘要，避免上一条的关系或历史残留。
const panel = ref('summary')
const shortDate = (value:string) => new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai', month:'2-digit', day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(new Date(value))
const selected = ref('')
// 两个窗口都有效时才显示变化，避免把空样本当成零。
const delta = computed(() => {
  const [now, prior] = result.value?.windows ?? []
  return now?.score == null || prior?.score == null ? null : Math.round((now.score - prior.score)*10)/10
})
const active = computed(() => result.value?.events.find(e => e.id === selected.value) ?? result.value?.events[0])
const failed = ref(false)
type Review = Pick<StockEvent,'id'|'history'> & {
  memory?:{ start:string; end:string; scanned:number; truncated:boolean; candidates:number; matches:StockEvent['history'] }[]
  windows?:Distribution[]; as_of:string
  encoder:string|null; reader:string|null; candidates:number; semantic:string|null; warning?:string
  verdict:string; reason:string|null; quote:string|null; interpretation?:string
  assessment?:string; assessment_reason?:string; actor?:string; role?:string; event_status?:string
}
const review = ref<Review>()
const analyzing = ref(false)
const warning = ref('')
type WebResult = { title:string; url:string; snippet:string; published_at:string|null; fetched_at:string }
const webResults = ref<WebResult[]>()
const webScope = ref('')
const webBusy = ref(false)
const webError = ref('')
let webRequest:AbortController | undefined

async function searchWeb() {
  if (!active.value || webBusy.value) return
  const controller = webRequest = new AbortController()
  webBusy.value = true
  webError.value = ''
  try {
    const { data } = await requestRaw<{ results:WebResult[]; search_scope:string }>({
      url:'/stocks/' + encodeURIComponent(props.symbol) + '/events/' + active.value.id + '/web-search',
      method:'POST', headers:{ 'X-FiReT-Settings':'1' }, signal:controller.signal, timeout:60000,
    })
    if (!controller.signal.aborted) {
      webResults.value = data.results
      webScope.value = data.search_scope
    }
  } catch (error) {
    const detail = isAxiosError(error) ? error.response?.data?.detail : undefined
    if (!controller.signal.aborted) webError.value = typeof detail === 'string' ? detail : '联网搜索失败。'
  } finally {
    if (!controller.signal.aborted) webBusy.value = false
  }
}
const history = computed(() => review.value?.history ?? active.value?.history ?? [])
let inference:AbortController | undefined

// 把分析绑定到原文和证券，切换时丢弃迟到的响应。
watch(() => [props.symbol, active.value?.id, active.value?.evidence].join('|'), () => {
  inference?.abort()
  webRequest?.abort()
  webBusy.value = false
  webResults.value = undefined
  webScope.value = ''
  webError.value = ''
  panel.value = 'summary'
  review.value = undefined
  analyzing.value = false
  warning.value = ''
})
async function inspect() {
  if (!active.value || !result.value || analyzing.value) return
  const controller = inference = new AbortController()
  analyzing.value = true
  warning.value = ''
  try {
    const { data } = await requestRaw<Review>({
      url:'/stocks/' + encodeURIComponent(props.symbol) + '/events/' + active.value.id + '/similar',
      params:{ as_of:result.value.as_of }, signal:controller.signal, timeout:120000,
    })
    if (!controller.signal.aborted && active.value?.id === data.id) review.value = data
  } catch (error) {
    // 仅显示后端返回的业务提示，保留原始证据和基础检索结果。
    const detail = isAxiosError(error) ? error.response?.data?.detail : undefined
    if (!controller.signal.aborted) warning.value = typeof detail === 'string' ? detail : '事件分析暂不可用，请稍后重试。'
  } finally {
    if (!controller.signal.aborted) analyzing.value = false
  }
}
const busy = ref(false)
const time = (date:string) => new Date(date).toLocaleString('zh-CN', { timeZone:'Asia/Shanghai', hour12:false })
const signed = (n:number|null) => n === null ? '—' : (n > 0 ? '+' : '') + n
const tone = (key:string) => key === '正面' ? 'text-rise' : key === '负面' ? 'text-fall' : 'text-subtle'
const safe = (url:string) => /^https?:\/\//i.test(url)
let pending:AbortController | undefined

// 换股立即清空旧证据，同股刷新时保留当前选中项。
async function refresh() {
  pending?.abort()
  const controller = pending = new AbortController()
  busy.value = true
  failed.value = false
  try {
    const { data } = await requestRaw<Analysis>({
      url:'/stocks/' + encodeURIComponent(props.symbol) + '/sentiment', signal:controller.signal,
    })
    if (!controller.signal.aborted) result.value = data
  } catch (err) {
    if (!controller.signal.aborted) {
      console.warn('[StockSentiment] Failed to refresh stock sentiment:', err)
      failed.value = true
    }
  } finally {
    if (!controller.signal.aborted) busy.value = false
  }
}
watch(() => props.symbol, () => {
  selected.value = ''
  result.value = undefined
  void refresh()
}, { immediate:true })
const timer = setInterval(() => { if (!document.hidden && !busy.value) void refresh() }, 60000)
onUnmounted(() => { clearInterval(timer); pending?.abort(); inference?.abort(); webRequest?.abort() })
</script>

<template>
  <section class="sentiment text-ink" aria-label="个股新闻情绪" :aria-busy="busy">
    <div class="heading" >
      <h2 class="text-2xl font-semibold">新闻情绪</h2>
      <span v-if="result" class="text-sm text-subtle">截至 {{ time(result.as_of) }} GMT+8</span>
      <Primitive as="button" aria-label="刷新新闻情绪" class="refresh" :disabled="busy" @click="refresh">
        <RefreshCw :size="16" :class="{ 'animate-spin':busy }"/>
      </Primitive>
    </div>
    <p v-if="failed" role="alert">情绪更新失败，请重试。{{ result ? '当前保留上次结果。' : '' }}</p>
    <p v-else-if="!result">正在分析关联新闻…</p>
    <template v-if="result">
      <div class="summary-line">
        <div v-for="(w,i) in result.windows" :key="i" class="window">
          <span>{{ i ? '前 24 小时' : '近 24 小时' }}</span>
          <template v-if="w.total">
            <strong>净值 {{ signed(w.score) }}</strong>
            <span v-if="!i && delta !== null">变化 {{ signed(delta) }}</span>
            <span v-for="k in ['正面','中性','负面','分歧','待核实']" :key="k" :class="tone(k)">{{ k }} {{ w.counts[k] || 0 }}</span>
          </template>
          <span v-else class="text-subtle">暂无事件</span>
        </div>
        <details class="method">
          <summary>统计说明</summary>
          <p>近一年{{ result.truncated ? '仅取最新' : '检索' }} {{ result.scanned }} 篇关联新闻，合并相似转载。规则净值 =（正面 − 负面）/ 有效事件 × 100，分歧和待核实不计入。
            <span v-if="result.market.day">{{ result.market.day }} 不复权收盘 {{ result.market.close }}</span>
          </p>
        </details>
      </div>
      <div v-if="active" class="workspace">
        <div class="min-w-0">
          <h3 class="list-heading">最近事件 <span>{{ result.events.length }}</span></h3>
          <!-- 沿用 shadcn-vue 邮件列表的上下两行与时间布局，主题和选中态使用本项目变量。 -->
          <div class="events">
            <Primitive v-for="e in result.events" :key="e.id" as="button" :aria-pressed="active.id===e.id"
              class="event hover-row inset-row" @click="selected=e.id">
              <span class="metadata">
                <span :class="tone(e.label)">● {{ e.label }}</span>{{ e.kind }}
                <span v-if="e.reports>1">{{ e.reports }} 篇</span>
                <time>{{ shortDate(e.published) }}</time>
              </span>
              <span class="headline">{{ e.title }}</span>
            </Primitive>
          </div>
        </div>
        <TabsRoot v-model="panel" class="reader" aria-live="polite">
          <TabsList class="tabs" aria-label="事件资料">
            <TabsTrigger value="summary">事件解读</TabsTrigger>
            <TabsTrigger value="history">历史对照</TabsTrigger>
            <TabsTrigger value="relations">关联企业</TabsTrigger>
          </TabsList>
          <TabsContent value="summary" class="pane">
          <h3 class="font-semibold">{{ active.source }} · {{ time(active.published) }}</h3>
          <p class="my-3 break-words leading-7">{{ active.evidence }}</p>
          <a v-if="safe(active.url)" class="inline-flex items-center gap-1 text-sm text-focus" :href="active.url" target="_blank" rel="noopener noreferrer">查看原文 <ExternalLink :size="14"/></a>
          <div class="mt-4">
            <Primitive as="button" class="inspect" :disabled="webBusy" @click="searchWeb">
              {{ webBusy ? '正在联网搜索…' : '联网核实' }}
            </Primitive>
            <p v-if="webError" role="alert" class="mt-2 text-sm">{{ webError }}</p>
            <template v-if="webResults">
              <p class="mt-3 text-sm text-subtle">外部搜索结果 · 仅供核对，未计入情绪统计</p>
              <p v-if="webScope === 'web_fallback'" class="text-sm text-subtle">新闻引擎未返回结果，以下为网页补查结果。</p>
              <p v-if="!webResults.length" class="text-sm text-subtle">未找到相关网页。</p>
              <div v-for="item in webResults" :key="item.url" class="mt-3 text-sm">
                <a v-if="safe(item.url)" :href="item.url" target="_blank" rel="noopener noreferrer" class="text-focus">{{ item.title }} ↗</a>
                <p class="text-subtle">{{ item.published_at || '发布时间未知' }} · 查询于 {{ time(item.fetched_at) }}</p>
                <p>{{ item.snippet }}</p>
              </div>
            </template>
          </div>
          <template v-if="active.batch?.facts.length">
            <p class="mt-4 text-sm text-subtle">批量核验 · {{ active.batch.facts[0]?.reader }} · {{ time(active.batch.created) }}</p>
            <div v-for="(fact, index) in active.batch.facts" :key="index" class="mt-2 break-words text-sm leading-6">
              <span :class="tone(fact.interpretation)">{{ fact.interpretation }}</span>
              {{ fact.actor }} · {{ fact.role }} · {{ fact.event_status }}
              <p class="text-subtle">{{ [fact.relevance !== '不明确' && fact.relevance+'关联', fact.strength !== '不明确' && '影响'+fact.strength, fact.horizon !== '不明确' && fact.horizon].filter(Boolean).join(' · ') }}</p>
              <p>{{ fact.reason }}</p>
              <p v-if="fact.quote !== active.evidence" class="text-subtle">依据「{{ fact.quote }}」</p>
            </div>
          </template>
          <template v-if="active.progress?.length">
            <h3 class="mt-4 font-semibold">项目进展 · {{ active.progress[0]?.match }} {{ active.progress[0]?.project }}</h3>
            <p>{{ time(active.published) }} · {{ active.stage }} · 当前披露</p>
            <p v-for="entry in active.progress" :key="entry.id" class="mt-2 text-sm text-subtle">
              {{ time(entry.published) }} · {{ entry.stage }} ·
              <a v-if="safe(entry.url)" :href="entry.url" target="_blank" rel="noopener noreferrer" class="hover:text-focus">{{ entry.title }}</a>
              <span v-else>{{ entry.title }}</span>
            </p>
          </template>
          <div class="mt-4 border-y border-subtle/20 py-4">
            <Primitive as="button" :disabled="analyzing" class="inspect" @click="inspect">
              {{ analyzing ? '正在调用模型 API…' : review ? '重新分析事件' : '分析事件并检索历史' }}
            </Primitive>
            <p v-if="warning" role="alert" class="mt-2 text-sm">{{ warning }}</p>
            <template v-if="review">
              <!-- 使用原有情绪颜色和文字层级，核验结果只对应本次选择的事件。 -->
              <p class="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 font-semibold">
                <span v-if="review.reader && review.assessment">综合判断 · <span :class="tone(review.assessment)">{{ review.assessment }}</span></span>
                <span :class="{ 'text-sm font-normal text-subtle': review.reader && review.assessment }">规则判断 · {{ active.label }}</span>
              </p>
              <p v-if="review.actor" class="mt-2 break-words text-sm text-subtle">
                {{ review.role }} · {{ review.actor }} · {{ review.event_status }}
              </p>
              <p v-if="review.windows" class="mt-2 text-sm">向量原型净值 · 近 24 小时 {{ signed(review.windows[0]?.score ?? null) }} · 前 24 小时 {{ signed(review.windows[1]?.score ?? null) }} · 截至 {{ time(review.as_of) }}</p>
              <p class="my-2 text-sm text-subtle"><span v-if="review.semantic">向量原型 {{ review.semantic }} · </span>{{ review.reader ?? '模型解读' }} {{ review.interpretation ?? '暂无结论' }}<span v-if="review.verdict === '分歧'"> · 方向存在分歧</span></p>
              <p v-if="review.warning" role="alert" class="my-2 text-sm">{{ review.warning }}</p>
              <p v-if="review.assessment_reason && (review.assessment !== active.label || review.assessment !== review.interpretation)" class="mb-2 text-sm">{{ review.assessment_reason }}</p>
              <p v-if="review.reason" class="break-words leading-7">{{ review.reason }}</p>
              <p v-if="review.quote" class="mt-2 break-words text-sm text-subtle">依据「{{ review.quote }}」</p>
              <p class="mt-2 text-xs text-subtle">{{ review.encoder ?? '文本检索' }} · {{ review.candidates }} 件历史候选 · 仅供研究</p>
            </template>
          </div>
          </TabsContent>
          <TabsContent value="history" class="pane">
          <h3 class="mt-6 font-semibold">历史相似事件 · {{ review?.encoder ? '语义检索' : '文本检索' }}</h3>
          <p v-if="!history.length" class="mt-3 text-subtle">未检索到足够相似的同股历史事件</p>
          <template v-else>
            <p class="my-2 text-sm text-subtle">从事件前收盘起算，依次显示不复权涨跌幅与相对 {{ result.market.benchmark }} 的差值（百分点）。缺失用 — 表示。</p>
            <article v-for="h in history" :key="h.id" class="border-b border-subtle/20 py-3">
              <div class="mb-1 text-sm text-subtle">{{ time(h.published) }} · {{ h.source }} · {{ review?.encoder ? '向量' : '文本' }}相似度 {{ h.similarity }}%</div>
              <a :href="safe(h.url)?h.url:undefined" target="_blank" rel="noopener noreferrer" class="hover:text-focus">{{ h.title }}</a>
              <p v-if="h.evidence !== h.title" class="mt-1 text-sm text-subtle">{{ h.evidence }}</p>
              <div class="mt-2 flex flex-wrap justify-between gap-2 text-sm tabular-nums">
                <span v-for="(r,i) in h.returns" :key="r.day">
                  {{ [1,3,5][i] }}日 {{ r.pending ? '待收盘' : (r.change===null?'—':signed(r.change)+'%')+' / '+signed(r.excess) }}
                </span>
              </div>
            </article>
          </template>
          <template v-if="review?.memory?.length">
            <h3 class="mt-6 font-semibold">长期事件记忆</h3>
            <section v-for="period in review.memory" :key="period.start" class="border-b border-subtle/20 py-3">
              <p class="text-sm text-subtle">{{ period.start.slice(0,10) }} 至 {{ period.end.slice(0,10) }} · 读取 {{ period.scanned }} 篇 · 入围 {{ period.candidates }} 件{{ period.truncated ? ' · 已达篇数上限' : '' }}</p>
              <p v-if="!period.matches.length" class="mt-1 text-sm text-subtle">该时段没有达到检索阈值的事件</p>
              <article v-for="entry in period.matches" :key="entry.id" class="mt-3">
                <a :href="safe(entry.url)?entry.url:undefined" class="hover:text-focus" target="_blank" rel="noopener noreferrer">{{ entry.title }}</a>
                <p class="mt-1 text-xs text-subtle">{{ time(entry.published) }} · {{ entry.source }} · {{ entry.label }} · {{ review.encoder ? '向量' : '文本' }}相似度 {{ entry.similarity }}%</p>
                <p class="mt-1 text-sm">{{ entry.evidence }}</p>
                <p class="mt-1 flex flex-wrap gap-3 text-sm tabular-nums">
                  <span v-for="(r,i) in entry.returns" :key="r.day">{{ [1,3,5][i] }}日 {{ r.change===null?'—':signed(r.change)+'%' }} / {{ signed(r.excess) }}</span>
                </p>
              </article>
            </section>
          </template>
          </TabsContent>
          <TabsContent value="relations" class="pane">
          <StockEventConnections :symbol="symbol" :event-id="active.id" :cutoff="result.as_of" />
          </TabsContent>
        </TabsRoot>
      </div>
      <p v-else class="text-subtle">暂无可提取的个股事件</p>
    </template>
  </section>
</template>

<style scoped>
/* 旧页面没有启用全局样式重置，只在情绪模块清理原生按钮外观。 */
.sentiment { --line:color-mix(in srgb,var(--region-muted) 23%,transparent); margin-bottom:48px;font:inherit;color:var(--region-ink);container-type:inline-size }
.sentiment :deep(button) { appearance:none;border:0;background:none;color:inherit;font:inherit;cursor:pointer;padding:0 }
.sentiment :deep(button:focus-visible) { outline:2px solid var(--region-focus);outline-offset:-2px }
.sentiment :deep(button:disabled) { opacity:.6;cursor:wait }
.heading,.summary-line,.metadata,.window,.tabs,.list-heading { display:flex;align-items:center;gap:12px;flex-wrap:wrap }
.heading h2 { font-size:26px;line-height:36px;margin-right:auto }
.heading span,.metadata,.summary-line,.list-heading span { font-size:13px;color:var(--region-muted);font-weight:400 }
.sentiment .refresh { display:grid;place-items:center;width:32px;height:32px;border-radius:50% }
.summary-line { margin:16px 0 20px;padding:14px 0;border-block:1px solid var(--line);gap:12px 30px;line-height:22px }
.window>span:first-child,.window strong { color:var(--region-ink);font-weight:500 }
.method { margin-left:auto;cursor:pointer }
.method[open] { width:100% }
.method p { padding-top:8px }
.workspace { display:grid;grid-template-columns:minmax(0,42fr) minmax(0,58fr);gap:32px }
.tabs,.list-heading { height:44px;border-bottom:1px solid var(--line);font-size:16px }
.tabs { gap:24px }
.sentiment .tabs :deep(button) { height:100%;color:var(--region-muted);font-size:15px }
.sentiment .tabs :deep(button[data-state=active]) { background:transparent!important;box-shadow:inset 0 -2px var(--region-ink);color:var(--region-ink);font-weight:600 }
.events { max-height:520px;overflow:auto;scrollbar-width:thin;scrollbar-color:var(--control-selected) transparent }
.sentiment .event { display:block;width:100%;text-align:left;padding:16px;border-bottom:1px solid var(--line);border-radius:8px }
.sentiment .refresh:hover { background:var(--region-hover) }
.sentiment button.event[aria-pressed=true] { background:var(--region-hover);box-shadow:inset 3px 0 var(--region-focus) }
.metadata { font-size:12px;line-height:18px;gap:8px }
.metadata time { margin-left:auto;font-variant-numeric:tabular-nums }
.headline { display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin-top:6px;font-size:15px;line-height:23px;font-weight:500 }
.reader { min-width:0;border-left:1px solid var(--line);padding-left:30px }
.pane { font-size:15px;line-height:1.7;overflow-wrap:anywhere;padding:18px 0 }
.pane :deep(h3) { font-size:15px;margin:0 0 10px }
.pane :deep(p:not(:empty)) { margin:8px 0 }
.pane :deep(a) { color:var(--region-focus) }
.pane :deep(article) { border-bottom:1px solid var(--line);padding:14px 0 }
.pane :deep(section) { margin:0;border:0;padding:0 }
.sentiment .inspect { border:1px solid var(--line);border-radius:8px;font-size:14px;font-weight:500;padding:8px 14px;background:var(--region-hover) }
.sentiment .inspect:hover { color:var(--region-focus) }
@container(max-width:760px) {
 .workspace { grid-template-columns:100%;gap:20px }
 .reader { padding:0;border:none }
 .events { max-height:268px }
 .heading h2 { font-size:21px }
 .heading span { font-size:11px }
 .tabs { gap:16px }
 .method { margin:0 }
}
</style>

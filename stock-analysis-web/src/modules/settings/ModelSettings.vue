<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { isAxiosError } from 'axios'
import { CheckCircle2, Eye, EyeOff, RefreshCw, Unplug } from '@lucide/vue'
import { AlertDialogRoot, AlertDialogTrigger, AlertDialogPortal, AlertDialogOverlay, AlertDialogContent,
  AlertDialogTitle, AlertDialogDescription, AlertDialogCancel, AlertDialogAction } from 'reka-ui'
import { requestRaw } from '../../platform/http'
import AppSelect from '../../components/ui/AppSelect.vue'

type Settings = { configured: boolean; base_url: string; model: string; embedding_model: string }
type Action = 'GET' | 'PUT' | 'DELETE' | 'list' | 'test'
const saved = ref<Settings>({ configured: false, base_url: '', model: '', embedding_model: '' })
const url = ref('')
const key = ref('')
const model = ref('')
const embedding = ref('')
const visible = ref(false)
const manual = ref(false)
const models = ref<string[]>([])
const busy = ref<Action | ''>('GET')
const loadingList = ref(false)
const listMessage = ref('')
const error = ref('')
const notice = ref('')
const base = computed(() => url.value.trim().replace(/\/+$/, ''))
const reuseKey = computed(() => saved.value.configured && base.value === saved.value.base_url)
const canList = computed(() => /^https:\/\/[^/\s]+/i.test(base.value) && (reuseKey.value || !!key.value.trim()))
const ready = computed(() => canList.value && !!model.value.trim() && !busy.value)
const useList = computed(() => models.value.length > 0 && !manual.value)
const changed = computed(() => !!key.value || base.value !== saved.value.base_url
  || model.value !== saved.value.model || embedding.value !== saved.value.embedding_model)
const modelOptions = computed(() => {
  const values = [...new Set([...models.value, ...(model.value ? [model.value] : [])])]
  return values.map(value => ({ value, label: value }))
})
const embeddingOptions = computed(() => [
  { value: '', label: '不启用，使用文本检索' },
  ...[...new Set([...(embedding.value ? [embedding.value] : []), ...models.value])].map(value => ({ value, label: value })),
])
let timer: ReturnType<typeof setTimeout> | undefined
let listing: AbortController | undefined
let keyAddress = ''
const lifecycle = new AbortController()

// 密钥只随请求体发送。已保存的密钥留在本机后端，表单始终只存新输入的内容。
async function request<T>(action: Action, signal: AbortSignal) {
  const post = action === 'list' || action === 'test'
  const { data } = await requestRaw<T>({
    url: '/settings/models' + (post ? '/' + action : ''),
    method: post ? 'POST' : action,
    headers: { 'X-FiReT-Settings': '1' },
    data: post || action === 'PUT' ? {
      base_url: base.value, api_key: key.value.trim(), model: model.value.trim(), embedding_model: embedding.value.trim(),
    } : undefined,
    timeout: action === 'test' ? 75000 : 16000, signal,
  })
  return data
}

function message(reason: unknown) {
  const detail = isAxiosError(reason) ? reason.response?.data?.detail : undefined
  return typeof detail === 'string' ? detail : '请求失败，请检查本机后端和网络连接。'
}

function cancelList() {
  clearTimeout(timer)
  listing?.abort()
  loadingList.value = false
}

async function refreshModels() {
  cancelList()
  if (!canList.value) return
  if (key.value) keyAddress = base.value
  const controller = listing = new AbortController()
  loadingList.value = true
  listMessage.value = ''
  try {
    const data = await request<{ models: string[] }>('list', controller.signal)
    if (controller.signal.aborted) return
    models.value = data.models
    if (!models.value.length) listMessage.value = '未返回可用模型，可手动输入模型名。'
  } catch (reason) {
    if (!controller.signal.aborted) listMessage.value = message(reason)
  } finally {
    if (!controller.signal.aborted) loadingList.value = false
  }
}

// 地址和密钥稳定后才请求目录。切换服务时取消旧请求，避免过期结果覆盖当前列表。
watch([base, key], ([address, draftKey], [previous, priorKey]) => {
  if (busy.value) return
  cancelList()
  models.value = []
  listMessage.value = ''
  manual.value = false
  if (draftKey !== priorKey) keyAddress = draftKey ? address : ''
  if (address !== previous) {
    // 已在其他地址填写的草稿密钥也不能自动发送给新服务。
    if (keyAddress && keyAddress !== address && key.value) {
      key.value = ''
      visible.value = false
    }
    model.value = reuseKey.value ? saved.value.model : ''
    embedding.value = reuseKey.value ? saved.value.embedding_model : ''
  }
  if (canList.value) timer = setTimeout(refreshModels, 700)
}, { flush: 'sync' })

watch([url, key, model, embedding], () => {
  if (!busy.value) notice.value = error.value = ''
}, { flush: 'sync' })

async function run(action: Exclude<Action, 'list'>) {
  busy.value = action
  error.value = notice.value = ''
  try {
    if (action === 'test') {
      const result = await request<{ elapsed_ms: number }>(action, lifecycle.signal)
      notice.value = (embedding.value.trim() ? '聊天和向量模型连接成功' : '聊天模型连接成功') + ' · ' + result.elapsed_ms + ' ms'
      return
    }
    const data = await request<Settings>(action, lifecycle.signal)
    saved.value = data
    url.value = data.base_url
    model.value = data.model
    embedding.value = data.embedding_model
    key.value = ''
    visible.value = false
    if (action === 'GET' && canList.value) void refreshModels()
    if (action === 'PUT') notice.value = '配置已保存，下次分析将立即使用新模型。'
    if (action === 'DELETE') {
      cancelList()
      models.value = []
      listMessage.value = ''
      notice.value = '已停用新闻模型并清除保存的密钥。'
    }
  } catch (reason) {
    error.value = message(reason)
  } finally {
    busy.value = ''
  }
}

onMounted(() => run('GET'))
onBeforeUnmount(() => {
  lifecycle.abort()
  key.value = ''
  cancelList()
})
// 自动任务只读取已保存的模型，与上方服务草稿分开提交。
type Plan = { enabled:boolean; symbols:string[]; daily:number; batch:number }
type Schedule = { plan:Plan; usage:{ calls:number; valid:number; total:number; status:string } }
const schedule = ref<Schedule>()
const symbols = ref('')
const savingPlan = ref(false)
const planNotice = ref('')
async function syncPlan(save=false) {
  savingPlan.value = true
  planNotice.value = ''
  try {
    const { data } = await requestRaw<Schedule>({
      url:'/settings/models/schedule', method:save?'PUT':'GET',
      headers:{'X-FiReT-Settings':'1'}, signal:lifecycle.signal,
      data:save?{...schedule.value?.plan,symbols:symbols.value.toUpperCase().split(/[，,\s]+/).filter(Boolean)}:undefined,
    })
    schedule.value=data
    symbols.value=data.plan.symbols.join(', ')
    if(save) planNotice.value='已保存自动核验计划'
  } catch (err) {
    const detail=isAxiosError(err) && err.response?.data?.detail
    planNotice.value=typeof detail==='string'?detail:'无法更新计划，请检查证券代码和请求上限。'
  } finally { savingPlan.value=false }
}
onMounted(()=>void syncPlan())
</script>

<template>
  <form class="model-form" autocomplete="off" aria-labelledby="model-title" @submit.prevent="ready && run('PUT')">
    <div class="row head">
      <div>
        <h2 id="model-title">模型配置</h2>
        <p>配置研究助手和新闻分析使用的模型服务。</p>
      </div>
      <span class="state" :class="{ active: saved.configured && !changed }">{{ changed ? '未保存' : saved.configured ? '已配置' : '未配置' }}</span>
    </div>
    <fieldset :disabled="!!busy">
      <div class="fields">
        <label>API 地址
          <input v-model="url" type="url" required placeholder="https://api.example.com/v1" maxlength="2048"
            autocomplete="off" spellcheck="false" aria-describedby="model-help" />
        </label>
        <div>
          <label for="model-key">API Key</label>
          <div class="secret">
            <input id="model-key" v-model="key" :type="visible ? 'text' : 'password'" :required="!reuseKey" maxlength="4096"
              :placeholder="reuseKey ? '已保存，留空沿用原密钥' : '输入 API Key'" autocomplete="new-password" spellcheck="false" />
            <button type="button" class="eye" :aria-label="visible ? '隐藏新密钥' : '显示新密钥'" @click="visible = !visible">
              <component :is="visible ? EyeOff : Eye" :size="17" />
            </button>
          </div>
        </div>
      </div>
      <p id="model-help" class="hint">填写包含版本路径的 HTTPS 基址。密钥由 Windows 加密保存在本机，更换地址需重新填写。</p>
      <div class="row catalog">
        <span>{{ loadingList ? '正在获取模型…' : models.length ? '已获取 ' + models.length + ' 个模型' : '填写地址和密钥后自动获取模型' }}</span>
        <button type="button" class="link" :disabled="loadingList || !canList" @click="refreshModels">
          <RefreshCw :size="14" :class="{ 'animate-spin': loadingList }" />刷新列表
        </button>
        <button v-if="models.length" type="button" class="link" @click="manual = !manual">{{ manual ? '从列表选择' : '手动输入' }}</button>
      </div>
      <p v-if="listMessage" role="alert" class="error">{{ listMessage }}</p>
      <div class="fields">
        <label>聊天模型
          <AppSelect v-if="useList" v-model="model" label="聊天模型" :options="modelOptions" />
          <input v-else v-model="model" required maxlength="512" placeholder="选择或输入模型名" spellcheck="false" aria-describedby="chat-model-help" />
          <small id="chat-model-help" class="field-help">用于助手回答、会话标题和新闻分析。思考强度取决于模型服务支持情况。</small>
        </label>
        <label>向量模型<span class="optional">可选</span>
          <AppSelect v-if="useList" v-model="embedding" label="向量模型" :options="embeddingOptions" />
          <input v-else v-model="embedding" maxlength="512" placeholder="留空使用文本检索" spellcheck="false" aria-describedby="embedding-model-help" />
          <small id="embedding-model-help" class="field-help">用于新闻事件的语义检索与匹配，留空时使用文本检索。</small>
        </label>
      </div>
      <div class="row actions">
        <button type="submit" class="save" :disabled="!ready">{{ busy === 'PUT' ? '保存中…' : '保存配置' }}</button>
        <button type="button" :disabled="!ready" @click="run('test')">{{ busy === 'test' ? '测试中…' : '测试连接' }}</button>
        <AlertDialogRoot v-if="saved.configured">
          <AlertDialogTrigger as-child><button type="button" class="link remove"><Unplug :size="15" />停用并清除</button></AlertDialogTrigger>
          <AlertDialogPortal>
            <AlertDialogOverlay class="model-dialog-overlay" />
            <AlertDialogContent class="model-dialog">
              <AlertDialogTitle>停用模型配置？</AlertDialogTitle>
              <AlertDialogDescription>本机保存的模型密钥将被清除。</AlertDialogDescription>
              <div class="dialog-actions"><AlertDialogCancel>取消</AlertDialogCancel><AlertDialogAction @click="run('DELETE')">停用并清除</AlertDialogAction></div>
            </AlertDialogContent>
          </AlertDialogPortal>
        </AlertDialogRoot>
      </div>
    </fieldset>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <p v-if="notice" class="success" role="status"><CheckCircle2 :size="16" />{{ notice }}</p>
  </form>
  <form class="model-form schedule" @submit.prevent="syncPlan(true)">
    <h2>新闻自动核验</h2>
    <p>后端运行时每 5 分钟轮询一次，每轮最多一次 API 请求。仅使用已保存的模型，可能产生费用。</p>
    <fieldset v-if="schedule" :disabled="savingPlan">
      <div class="fields">
        <label>核验状态
          <AppSelect :model-value="schedule.plan.enabled ? 'on' : 'off'" label="核验状态"
            :options="[{ value: 'off', label: '关闭' }, { value: 'on', label: '开启' }]"
            @update:model-value="value => schedule && (schedule.plan.enabled = value === 'on')" />
        </label>
        <label>证券代码<input v-model="symbols" placeholder="SSE:600284, SZSE:002350" :required="schedule.plan.enabled" /></label>
        <label>每日自动请求上限<input v-model.number="schedule.plan.daily" type="number" min="1" max="200" required /></label>
        <label>每批新闻数<input v-model.number="schedule.plan.batch" type="number" min="1" max="3" required /></label>
      </div>
      <p class="hint">今日已请求 {{ schedule.usage.calls }} 次 · 有效 {{ schedule.usage.valid }}/{{ schedule.usage.total }} 条 · {{ schedule.usage.status }}</p>
      <div class="row actions"><button type="submit" class="save">保存核验计划</button><button type="button" @click="syncPlan()">重新载入</button></div>
    </fieldset>
    <p role="status">{{ planNotice }}</p>
  </form>
</template>

<style scoped>
/* 沿用设置页的按钮尺度、主题色与卡片内边距，小屏改为单列。 */
.model-form { --line: var(--color-divider-primary, #787b8655); --muted: var(--color-text-secondary, #787b86); }
.schedule { margin-top:28px; padding-top:24px; border-top:1px solid var(--line) }
.schedule .fields { margin-top:16px }
fieldset { min-width: 0; margin: 0; padding: 0; border: 0; }
.row, button, .success { display: flex; align-items: center; gap: 8px; }
.head { align-items: flex-start; justify-content: space-between; margin-bottom: 20px; }
h2 { font-size: 18px; font-weight: 600; margin: 0 0 4px; }
p, .catalog, .optional { margin: 0; color: var(--muted); }
.state { white-space: nowrap; color: var(--muted); font-size: 13px; }
.state.active { color: #089981; }
.fields { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 16px; }
.fields :deep(.select-trigger) { margin-top: 7px; }
label { display: block; min-width: 0; font-weight: 600; }
.optional, .hint { font-weight: 400; font-size: 12px; }
.optional { margin-left: 6px; }
.field-help { display: block; margin-top: 6px; color: var(--muted); font-size: 12px; font-weight: 400; line-height: 1.5; }
.hint { margin-top: 8px; }
input, select, button { background: transparent; color: inherit; font: inherit; font-weight: 400; border: 1px solid var(--line); border-radius: 7px; }
input, select { display: block; box-sizing: border-box; height: 42px; width: 100%; padding: 0 12px; margin-top: 7px; }
option { background: var(--color-bg-primary, #fff); color: var(--color-text-primary, #202430); }
input:focus, select:focus { outline: 2px solid #2962ff; outline-offset: -1px; }
.secret { display: block; position: relative; }
.secret input { padding-right: 42px; }
button { cursor: pointer; padding: 8px 16px; }
.eye { position: absolute; right: 0; top: 0; height: 100%; padding: 0 12px; color: var(--muted); border: 0; }
.catalog, .actions { flex-wrap: wrap; }
.catalog { margin: 20px 0 10px; border-top: 1px solid var(--line); padding-top: 16px; font-size: 13px; gap: 14px; }
.catalog span { margin-right: auto; }
.link { padding: 0; border: 0; color: #2962ff; gap: 5px; }
.actions { margin-top: 22px; gap: 10px; }
.save { color: white; background: #2962ff; border-color: #2962ff; }
.remove { margin-left: auto; color: var(--muted); }
button:disabled { opacity: .5; cursor: not-allowed; }
button:hover:enabled { filter: brightness(.88); }
.error, .success { margin-top: 12px; color: #089981; }
.error { color: #d33047; }
.catalog + .error { margin: 0 0 10px; }
:global(.model-dialog-overlay) { position: fixed; inset: 0; z-index: 2201; background: #0005; }
:global(.model-dialog) { position: fixed; z-index: 2202; top: 50%; left: 50%; transform: translate(-50%, -50%); width: min(320px, 90vw); box-sizing: border-box; padding: 18px; border: 1px solid #787b8640; border-radius: 13px; background: var(--color-bg-primary); color: var(--color-text-primary); }
:global(.model-dialog p) { color: var(--color-text-secondary); font-size: 13px; }
:global(.model-dialog .dialog-actions) { display: flex; justify-content: flex-end; gap: 8px; }
:global(.model-dialog button) { padding: 6px 10px; border: 1px solid #787b8640; border-radius: 7px; background: transparent; color: inherit; cursor: pointer; }
@media (max-width: 660px) {
  .fields { grid-template-columns: minmax(0,1fr); }
  .remove { margin-left: 0; }
}
</style>

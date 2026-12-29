<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, Bot, Database, Globe, SlidersHorizontal } from '@lucide/vue'
import { useMediaQuery } from '@vueuse/core'
import { TabsRoot, TabsList, TabsTrigger, TabsContent } from 'reka-ui'
import { AlertDialogRoot, AlertDialogTrigger, AlertDialogPortal, AlertDialogOverlay, AlertDialogContent,
  AlertDialogTitle, AlertDialogDescription, AlertDialogCancel, AlertDialogAction } from 'reka-ui'
import ModelSettings from './ModelSettings.vue'
import WebSearchSettings from './WebSearchSettings.vue'
import MarketRecoverySwitch from './MarketRecoverySwitch.vue'
import CopilotDisplaySettings from './CopilotDisplaySettings.vue'

type Task = { capability: string; status: string; tasks: number; rows_written: number; last_success_at: string | null }
const router = useRouter()
const route = useRoute()
const sections = [
  { id: 'general', label: '通用', icon: SlidersHorizontal },
  { id: 'models', label: '模型服务', icon: Bot },
  { id: 'search', label: '联网搜索', icon: Globe },
  { id: 'data', label: '数据采集', icon: Database },
] as const
const current = computed(() => sections.find(item => item.id === route.query.section) || sections[0])
const contentArea = ref<HTMLElement>()
watch(() => current.value.id, () => contentArea.value?.scrollTo({ top: 0 }))
const compact = useMediaQuery('(max-width: 760px)')
function selectSection(id: string | number) {
  if (typeof id !== 'string') return
  // 分类切换复用当前历史记录，返回时直接回到进入设置前的页面。
  void router.replace({ query: { ...route.query, section: id } })
}
function goBack() {
  const previous = router.options.history.state.back
  if (typeof previous === 'string' && previous.startsWith('/') && router.resolve(previous).name !== 'data-source-settings') {
    router.back()
  } else {
    void router.replace('/')
  }
}

const key = ref('')
const visible = ref(false)
const configured = ref(false)
const loading = ref(false)
const error = ref('')
const notice = ref('')
const tasks = ref<Task[]>([])
const names: Record<string, string> = { industry: '行业及概念', valuation: '最新估值', news: '个股新闻', history: '历史日线', income: '利润表', balance: '资产负债表', cashflow: '现金流量表' }
const states: Record<string, string> = { pending: '待采集', done: '已处理', partial: '继续分页', empty: '暂无数据', retry: '等待重试', deferred: '暂缓' }
let timer: ReturnType<typeof setInterval> | undefined

async function call(method = 'GET', body?: object) {
  const response = await fetch('/api/v1/settings/fuyao', {
    method, headers: { 'Content-Type': 'application/json', 'X-FiReT-Settings': '1' },
    body: body ? JSON.stringify(body) : undefined, cache: 'no-store', signal: AbortSignal.timeout(30000),
  })
  const data = await response.json()
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : '请求失败')
  return data
}
async function refresh() {
  try {
    const data = await call()
    configured.value = data.configured
    tasks.value = data.tasks || []
    if (data.error) error.value = data.error
  } catch {
    error.value = '无法读取数据源状态，请检查本地后端。'
  }
}
async function save() {
  if (!key.value.trim() || loading.value) return
  loading.value = true
  error.value = notice.value = ''
  try {
    await call('PUT', { api_key: key.value.trim() })
    key.value = ''
    visible.value = false
    notice.value = '连接验证成功，凭证已保存。'
    await refresh()
  } catch (reason) {
    error.value = reason instanceof Error ? reason.message : '保存失败'
  } finally {
    loading.value = false
  }
}
async function disconnect() {
  if (loading.value) return
  loading.value = true
  error.value = notice.value = ''
  try {
    await call('DELETE')
    key.value = ''
    visible.value = false
    notice.value = '已移除本机凭证，下一轮停止同花顺采集。'
    await refresh()
  } catch {
    error.value = '停用失败'
  } finally {
    loading.value = false
  }
}
onMounted(() => { void refresh(); timer = setInterval(refresh, 15000) })
onBeforeUnmount(() => { if (timer) clearInterval(timer); key.value = '' })
</script>

<template>
  <main class="settings-page">
    <div class="settings-shell">
      <button class="back" type="button" @click="goBack"><ArrowLeft :size="16" />返回上一页</button>
      <header class="page-heading"><h1>设置</h1><p>管理工作台、模型和数据服务。</p></header>
      <TabsRoot class="settings-layout" :model-value="current.id" :orientation="compact ? 'horizontal' : 'vertical'"
        @update:model-value="selectSection">
        <TabsList as="nav" class="section-nav" aria-label="设置分类">
          <TabsTrigger v-for="item in sections" :key="item.id" :value="item.id">
            <component :is="item.icon" :size="18" />{{ item.label }}
          </TabsTrigger>
        </TabsList>
        <div ref="contentArea" class="section-content">
          <!-- 分类切换时保留表单草稿。 -->
          <TabsContent value="general" as="section" force-mount class="panel">
            <CopilotDisplaySettings />
          </TabsContent>
          <TabsContent value="models" as="section" force-mount class="model-panels">
            <ModelSettings />
          </TabsContent>
          <TabsContent value="search" as="section" force-mount class="panel">
            <WebSearchSettings />
          </TabsContent>
          <TabsContent value="data" as="section" force-mount class="panel-stack">
            <div class="panel"><MarketRecoverySwitch /></div>
            <div class="panel">
              <div class="panel-head">
                <div><h3>同花顺 · 扶摇金融数据</h3><p>REST API · A 股历史行情、财务、行业及个股新闻</p></div>
                <span class="state" :class="{ active: configured }">{{ configured ? '已配置' : '未配置' }}</span>
              </div>
              <form class="provider-form" autocomplete="off" @submit.prevent="save">
                <label for="fuyao-key">API Key</label>
                <div class="key-row">
                  <input id="fuyao-key" v-model="key" :type="visible ? 'text' : 'password'" autocomplete="new-password"
                    spellcheck="false" :placeholder="configured ? '输入新的 API Key 替换凭证' : '粘贴扶摇 API Key'" maxlength="512">
                  <button class="secondary" type="button" @click="visible = !visible">{{ visible ? '隐藏' : '显示' }}</button>
                </div>
                <p class="hint">凭证由 Windows DPAPI 加密，保存在本机后端。</p>
                <div class="actions">
                  <button class="primary" :disabled="loading || !key.trim()" type="submit">{{ loading ? '处理中…' : '验证并启用' }}</button>
                  <AlertDialogRoot v-if="configured">
                    <AlertDialogTrigger as-child><button class="secondary" type="button" :disabled="loading">停用</button></AlertDialogTrigger>
                    <AlertDialogPortal>
                      <AlertDialogOverlay class="settings-dialog-overlay" />
                      <AlertDialogContent class="settings-dialog">
                        <AlertDialogTitle>停用同花顺数据源？</AlertDialogTitle>
                        <AlertDialogDescription>已采集数据将保留，本机凭证将被移除。</AlertDialogDescription>
                        <div class="dialog-actions">
                          <AlertDialogCancel>取消</AlertDialogCancel>
                          <AlertDialogAction @click="disconnect">停用</AlertDialogAction>
                        </div>
                      </AlertDialogContent>
                    </AlertDialogPortal>
                  </AlertDialogRoot>
                  <a href="https://fuyao.aicubes.cn/admin/" target="_blank" rel="noopener noreferrer">获取 API Key ↗</a>
                </div>
                <p v-if="error" class="error" role="alert">{{ error }}</p>
                <p v-if="notice" class="notice" role="status">{{ notice }}</p>
              </form>
            </div>
            <div class="panel">
              <div class="panel-head">
                <div><h3>补采任务</h3><p>查看各类数据的补采进度和最近成功时间。</p></div>
                <button class="secondary" type="button" @click="refresh">刷新</button>
              </div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>数据类型</th><th>状态</th><th>证券任务数</th><th>累计写入</th><th>最近成功</th></tr></thead>
                  <tbody>
                    <tr v-for="task in tasks" :key="task.capability + task.status">
                      <td>{{ names[task.capability] || task.capability }}</td><td>{{ states[task.status] || task.status }}</td>
                      <td>{{ task.tasks.toLocaleString() }}</td><td>{{ Number(task.rows_written || 0).toLocaleString() }}</td>
                      <td>{{ task.last_success_at ? new Date(task.last_success_at).toLocaleString('zh-CN') : '—' }}</td>
                    </tr>
                    <tr v-if="!tasks.length"><td colspan="5" class="empty">尚无采集任务，验证 API Key 后自动生成。</td></tr>
                  </tbody>
                </table>
              </div>
              <p class="hint">历史行情仅补缺，估值快照及概念数据单独保存。权限不足的能力自动暂缓。</p>
            </div>
          </TabsContent>
        </div>
      </TabsRoot>
    </div>
  </main>
</template>

<style scoped>
/* 设置分类与卡片沿用工作台主题，窄屏时分类导航转为横向排列。 */
.settings-page { height: 100dvh; overflow: hidden; box-sizing: border-box; padding: calc(var(--site-header-height, 64px) + 8px) 24px 16px; background: var(--color-bg-primary, #fff); color: var(--color-text-primary, #131722); font-size: 14px; line-height: 1.6; }
.settings-shell { max-width: 1440px; height: 100%; margin: 0 auto; display: flex; flex-direction: column; }
.settings-shell > .back { align-self: flex-start; }
.back { display: inline-flex; align-items: center; gap: 7px; border: 0; background: none; color: var(--color-text-secondary, #787b86); padding: 4px 0; font: inherit; cursor: pointer; }
.back:hover { color: var(--color-text-primary, #131722); }
.page-heading { margin: 6px 0 14px; }
h1, h2, h3, p { margin: 0; }
h1 { font-size: 24px; line-height: 1.3; font-weight: 650; letter-spacing: -.5px; }
.page-heading p, .panel-head p { color: var(--color-text-secondary, #787b86); margin-top: 2px; }
.settings-layout { flex: 1; min-height: 0; display: grid; grid-template-columns: 190px minmax(0, 1fr); gap: 36px; }
/* 分类留在布局中，右侧内容独立滚动。 */
.section-nav { display: flex; flex-direction: column; gap: 4px; align-self: start; }
.section-nav :deep(button) { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border: 0; border-radius: 9px; background: transparent; color: var(--color-text-secondary, #787b86); font: inherit; font-weight: 500; text-align: left; cursor: pointer; }
.section-nav :deep(button:hover), .section-nav :deep(button[data-state=active]) { background: color-mix(in srgb, var(--color-text-primary, #131722) 8%, transparent); color: var(--color-text-primary, #131722); }
.section-nav :deep(button[data-state=active]) { font-weight: 600; }
.section-content :deep([role=tabpanel][data-state=inactive]) { display: none; }
.section-content { min-width: 0; min-height: 0; overflow: auto; overscroll-behavior: contain; scrollbar-width: thin; scrollbar-color: #787b8650 transparent; container-type: inline-size; padding: 0 4px 12px 0; }
.panel, :deep(.model-form) { border: 1px solid var(--color-border, #787b8638); border-radius: 14px; padding: 22px 24px; background: var(--color-bg-primary, #fff); }
.panel-stack { display: flex; flex-direction: column; gap: 16px; }
.model-panels :deep(.schedule) { margin-top: 16px; }
/* 宽屏并排展示模型配置和核验计划，充分利用工作区宽度。 */
@container (min-width: 780px) {
  .model-panels { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, .9fr); gap: 16px; align-items: start; }
  .model-panels :deep(.schedule) { margin-top: 0; }
}
.panel-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 18px; }
h3 { font-size: 18px; line-height: 1.4; font-weight: 600; }
.state { white-space: nowrap; color: var(--color-text-secondary, #787b86); font-size: 13px; }
.state.active { color: #089981; }
.provider-form label { display: block; font-weight: 600; margin-bottom: 7px; }
.key-row, .actions, .dialog-actions { display: flex; align-items: center; gap: 8px; }
.key-row input { flex: 1; min-width: 0; box-sizing: border-box; height: 42px; border: 1px solid var(--color-border, #787b8660); border-radius: 8px; background: transparent; color: inherit; padding: 0 12px; font: inherit; }
.actions { margin-top: 16px; flex-wrap: wrap; }
.primary, .secondary, .dialog-actions :deep(button) { border: 1px solid var(--color-border, #787b8655); border-radius: 8px; padding: 8px 14px; background: transparent; color: inherit; font: inherit; cursor: pointer; }
.primary { background: #2962ff; border-color: #2962ff; color: #fff; }
button:disabled { opacity: .5; cursor: not-allowed; }
.actions a { color: #5278ff; text-decoration: none; margin-left: auto; }
.hint { font-size: 12px; color: var(--color-text-secondary, #787b86); margin-top: 10px; }
.error, .notice { margin-top: 10px; }
.error { color: #d33047; }
.notice { color: #089981; }
.table-wrap { overflow: auto; }
table { border-collapse: collapse; width: 100%; text-align: left; white-space: nowrap; }
td, th { padding: 10px 8px; border-bottom: 1px solid #787b8630; }
th { color: var(--color-text-secondary, #787b86); font-weight: 500; }
.empty { text-align: center; color: var(--color-text-secondary, #787b86); padding: 24px; }
:global(.settings-dialog-overlay) { position: fixed; inset: 0; background: #0006; z-index: 2201; }
:global(.settings-dialog) { position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%); width: min(360px, 90vw); box-sizing: border-box; padding: 22px; background: var(--color-bg-primary, #fff); color: var(--color-text-primary, #131722); border: 1px solid #787b8640; border-radius: 14px; z-index: 2202; }
:global(.settings-dialog p) { color: var(--color-text-secondary, #787b86); margin-top: 8px; }
:global(.settings-dialog .dialog-actions) { justify-content: flex-end; margin-top: 18px; }
@media (max-width: 760px) {
  .settings-page { padding: calc(var(--site-header-height, 64px) + 8px) 16px 12px; }
  .settings-layout { display: flex; flex-direction: column; gap: 12px; }
  .section-nav { flex-direction: row; overflow-x: auto; flex-shrink: 0; }
  .section-content { flex: 1; }
  .section-nav :deep(button) { white-space: nowrap; gap: 6px; padding: 8px 10px; }
  .panel, :deep(.model-form) { padding: 16px; }
  .page-heading { margin: 6px 0 12px; }
}
</style>

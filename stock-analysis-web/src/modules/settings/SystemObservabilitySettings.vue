<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { AlertTriangle, CheckCircle2, Cpu, RefreshCw, Server, ShieldCheck } from '@lucide/vue'
import { getCollectorHealth, type CollectorHealth, type CollectorQueueStatus } from './collector-api'

interface RuntimeMetadata {
  platform?: string
  credential_storage?: string
  docker?: boolean
  copilot_max_concurrency?: number
  [key: string]: unknown
}

interface BackendHealthResponse {
  status: string
  service?: string
  dependencies?: {
    database?: string
    [key: string]: string | undefined
  }
  runtime?: RuntimeMetadata
}

const props = withDefaults(defineProps<{ active?: boolean }>(), { active: true })

const windowOptions = [24, 72, 168] as const
const windowHours = ref<number>(24)
const loading = ref(false)
const loadedOnce = ref(false)
const lastCheckedAt = ref<Date | null>(null)
const healthLatencyMs = ref<number | null>(null)
const backendHealth = ref<BackendHealthResponse | null>(null)
const backendError = ref('')
const collectorHealth = ref<CollectorHealth | null>(null)
const collectorError = ref('')
const maintenanceBusy = ref<'delist' | 'dedupe' | ''>('')
const maintenanceNotice = ref('')
const maintenanceError = ref('')

let activeController: AbortController | undefined

const familyNames: Record<string, string> = {
  quote: '行情报价',
  quotes: '行情报价',
  market: '市场行情',
  breadth: '市场宽度',
  community: '社区热度趋势',
  delayed_quotes: '15 分钟延时行情',
  index_bars: '指数历史 K 线',
  indices_cn: 'A 股核心指数',
  indices_hk: '港股核心指数',
  live_indices: '指数实时快照',
  mover_logos: '企业标识补全',
  tradingview_stats_cn_am: 'A 股估值与财务统计',
  tradingview_stats_cn_pm: 'A 股盘后财务统计',
  tradingview_stats_hk: '港股估值与财务统计',
  eod_stocks: '盘后收盘补采',
  delisted_stocks: '退市股票核对',
  bars: '历史日线补采',
  history: '历史行情回补',
  minute: '分时行情',
  recover: '分时恢复队列',
  news: '资讯新闻',
  news_stock_v2: '个股新闻采集',
  news_archive_notice: '历史公司公告',
  news_notice_relink: '公告证券关联',
  company: '公司与财务',
  fundamentals: '基本面',
  technical: '技术指标',
  macro: '宏观指标',
  fuyao: '扶摇数据源',
}

const statusLabels: Record<string, string> = {
  ok: '成功',
  success: '成功',
  completed: '完成',
  partial: '部分完成',
  running: '运行中',
  pending: '待执行',
  done: '已完成',
  empty: '暂无数据',
  retry: '等待重试',
  deferred: '已暂缓',
  dead: '已终止',
  failed: '失败',
  error: '异常',
}

function formatCollectorNote(note: string | undefined): string {
  if (!note) return ''
  if (note.trim() === 'Historical run metrics; not a process liveness probe.') {
    return '以上为近窗口期历史执行指标统计，不代表实时后台进程存活探针。'
  }
  return note
}

const credentialStorageLabels: Record<string, string> = {
  dpapi: 'Windows DPAPI',
  'windows-dpapi': 'Windows DPAPI',
  fernet: 'Fernet 密钥文件加密',
  keyfile: '服务端密钥文件加密',
  file: '服务端加密存储',
  env: '环境变量密钥加密',
  keyring: '系统密钥环',
}

const backendOk = computed(
  () => backendHealth.value?.status === 'ok' && backendHealth.value.dependencies?.database !== 'unavailable',
)

const runtimeInfo = computed<RuntimeMetadata | null>(() => {
  const runtime = backendHealth.value?.runtime
  return runtime && typeof runtime === 'object' ? runtime : null
})

function formatStorageMode(mode: unknown): string {
  if (typeof mode !== 'string' || !mode.trim()) return '未上报'
  const normalized = mode.trim().toLowerCase()
  return credentialStorageLabels[normalized] || mode
}

function formatTime(value: string | Date | null | undefined): string {
  if (!value) return '—'
  const date = value instanceof Date ? value : new Date(value)
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString('zh-CN')
}

function statusTone(status: string): 'ok' | 'warn' | 'err' | 'muted' {
  const key = status.toLowerCase()
  if (['ok', 'success', 'completed', 'done'].includes(key)) return 'ok'
  if (['partial', 'retry', 'running', 'pending'].includes(key)) return 'warn'
  if (['failed', 'error', 'unavailable'].includes(key)) return 'err'
  return 'muted'
}

function queueSummaryText(queue: CollectorQueueStatus | undefined): string {
  if (!queue) return '未加载'
  if (!queue.configured) return '未配置任务队列'
  const ready = queue.ready_tasks ?? 0
  const expired = queue.expired_leases ?? 0
  return `就绪 ${ready} · 超时租约 ${expired}`
}

async function fetchBackendHealth(signal: AbortSignal): Promise<BackendHealthResponse> {
  const base = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
  const started = performance.now()
  const response = await fetch(base + '/health', {
    cache: 'no-store',
    signal,
    headers: { Accept: 'application/json' },
  })
  healthLatencyMs.value = Math.round(performance.now() - started)
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    const payload = (await response.json()) as BackendHealthResponse
    if (payload && typeof payload === 'object' && 'status' in payload) return payload
  }
  if (!response.ok) {
    throw new Error(`健康检查返回 HTTP ${response.status}`)
  }
  throw new Error('后端健康接口返回格式异常')
}

async function refresh() {
  activeController?.abort()
  const controller = new AbortController()
  activeController = controller
  loading.value = true
  backendError.value = ''
  collectorError.value = ''

  const [healthResult, collectorResult] = await Promise.allSettled([
    fetchBackendHealth(controller.signal),
    getCollectorHealth(windowHours.value, controller.signal),
  ])

  if (controller.signal.aborted) return

  if (healthResult.status === 'fulfilled') {
    backendHealth.value = healthResult.value
  } else {
    backendHealth.value = null
    healthLatencyMs.value = null
    backendError.value = healthResult.reason instanceof Error
      ? healthResult.reason.message
      : '无法连接到后端健康接口。'
  }

  if (collectorResult.status === 'fulfilled') {
    collectorHealth.value = collectorResult.value
  } else {
    collectorHealth.value = null
    collectorError.value = collectorResult.reason instanceof Error
      ? collectorResult.reason.message
      : '无法读取采集器健康状态。'
  }

  loadedOnce.value = true
  lastCheckedAt.value = new Date()
  loading.value = false
}

function selectWindow(hours: number) {
  if (windowHours.value === hours) return
  windowHours.value = hours
  void refresh()
}

async function runMaintenance(kind: 'delist' | 'dedupe') {
  if (maintenanceBusy.value) return
  maintenanceBusy.value = kind
  maintenanceNotice.value = ''
  maintenanceError.value = ''
  const base = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
  const endpoint = kind === 'delist' ? '/collectors/delisted/sync' : '/collectors/news/dedupe'
  try {
    const response = await fetch(base + endpoint, {
      method: 'POST',
      headers: { 'X-FiReT-Settings': '1', Accept: 'application/json' },
      cache: 'no-store',
    })
    const payload = await response.json()
    if (!response.ok) throw new Error(typeof payload?.detail === 'string' ? payload.detail : `操作失败 (${response.status})`)
    if (kind === 'delist') {
      const newly = Array.isArray(payload.newly_marked) ? payload.newly_marked.length : 0
      maintenanceNotice.value = `退市核对完成：拉取 ${payload.fetched ?? 0} 条，库内命中 ${payload.matched ?? 0} 只，本次新增标记 ${newly} 只。`
    } else {
      maintenanceNotice.value = `新闻去重完成：补齐指纹 ${payload.backfilled_fingerprints ?? 0} 条，清理重复 ${payload.deleted_rows ?? 0} 条，迁移关联 ${payload.migrated_links ?? 0} 条。`
    }
    void refresh()
  } catch (err) {
    maintenanceError.value = err instanceof Error ? err.message : '维护操作执行失败'
  } finally {
    maintenanceBusy.value = ''
  }
}

watch(
  () => props.active,
  isActive => {
    if (isActive && !loadedOnce.value && !loading.value) {
      void refresh()
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  activeController?.abort()
})
</script>

<template>
  <div class="obs-stack">
    <div class="section-bar">
      <div>
        <h2>系统与采集观测</h2>
        <p>实时查看后端数据库连接、运行环境配置以及采集角色运行记录。</p>
      </div>
      <div class="toolbar">
        <div class="window-pills" role="group" aria-label="观测时间窗口">
          <button
            v-for="hours in windowOptions"
            :key="hours"
            type="button"
            class="window-pill"
            :class="{ active: windowHours === hours }"
            :disabled="loading"
            @click="selectWindow(hours)"
          >
            {{ hours }}h
          </button>
        </div>
        <button type="button" class="refresh-btn" :disabled="loading" @click="refresh">
          <RefreshCw :size="14" :class="{ spin: loading }" aria-hidden="true" />
          {{ loading ? '刷新中…' : '刷新状态' }}
        </button>
      </div>
    </div>

    <div class="metric-grid">
      <section class="status-card" aria-label="后端与数据库状态">
        <div class="card-top">
          <span class="card-icon"><Server :size="17" aria-hidden="true" /></span>
          <h3>后端与数据库</h3>
          <span v-if="backendHealth" class="badge" :class="backendOk ? 'ok' : 'err'">
            <component :is="backendOk ? CheckCircle2 : AlertTriangle" :size="13" aria-hidden="true" />
            {{ backendOk ? '运行正常' : '服务异常' }}
          </span>
          <span v-else-if="backendError" class="badge err">连接失败</span>
          <span v-else class="badge muted">检测中</span>
        </div>
        <p v-if="backendError" class="card-error" role="alert">{{ backendError }}</p>
        <dl v-else class="kv-list">
          <div>
            <dt>服务标识</dt>
            <dd>{{ backendHealth?.service || '—' }}</dd>
          </div>
          <div>
            <dt>PostgreSQL</dt>
            <dd :class="backendHealth?.dependencies?.database === 'ok' ? 'text-ok' : backendHealth ? 'text-err' : ''">
              {{
                backendHealth?.dependencies?.database === 'ok'
                  ? '连接正常'
                  : backendHealth?.dependencies?.database || '—'
              }}
            </dd>
          </div>
          <div>
            <dt>接口响应</dt>
            <dd data-numeric>{{ healthLatencyMs !== null ? `${healthLatencyMs} ms` : '—' }}</dd>
          </div>
        </dl>
      </section>

      <section class="status-card" aria-label="运行环境与凭证存储">
        <div class="card-top">
          <span class="card-icon"><ShieldCheck :size="17" aria-hidden="true" /></span>
          <h3>运行环境与安全</h3>
          <span class="badge" :class="runtimeInfo ? 'ok' : 'muted'">
            {{ runtimeInfo ? (runtimeInfo.docker ? 'Docker 容器' : '宿主机') : '兼容模式' }}
          </span>
        </div>
        <dl v-if="runtimeInfo" class="kv-list">
          <div>
            <dt>运行平台</dt>
            <dd>{{ runtimeInfo.platform || '—' }}</dd>
          </div>
          <div>
            <dt>凭证存储</dt>
            <dd>{{ formatStorageMode(runtimeInfo.credential_storage) }}</dd>
          </div>
          <div>
            <dt>助手最大并发</dt>
            <dd data-numeric>
              {{
                typeof runtimeInfo.copilot_max_concurrency === 'number'
                  ? runtimeInfo.copilot_max_concurrency
                  : '—'
              }}
            </dd>
          </div>
        </dl>
        <p v-else class="card-hint">
          当前后端未返回 <code>runtime</code> 元数据，核心服务健康检查不受影响。
        </p>
      </section>

      <section class="status-card" aria-label="采集任务队列状态">
        <div class="card-top">
          <span class="card-icon"><Cpu :size="17" aria-hidden="true" /></span>
          <h3>采集队列概览</h3>
          <span v-if="collectorHealth" class="badge ok">已连通</span>
          <span v-else-if="collectorError" class="badge err">读取失败</span>
          <span v-else class="badge muted">检测中</span>
        </div>
        <p v-if="collectorError" class="card-error" role="alert">{{ collectorError }}</p>
        <dl v-else class="kv-list">
          <div>
            <dt>基本面队列</dt>
            <dd data-numeric>{{ queueSummaryText(collectorHealth?.fundamentals_queue) }}</dd>
          </div>
          <div>
            <dt>技术面队列</dt>
            <dd data-numeric>{{ queueSummaryText(collectorHealth?.technical_queue) }}</dd>
          </div>
          <div>
            <dt>最近检查</dt>
            <dd data-numeric>{{ formatTime(lastCheckedAt) }}</dd>
          </div>
        </dl>
      </section>
    </div>

    <section class="panel-card" aria-labelledby="collector-runs-title">
      <div class="panel-head">
        <div>
          <h3 id="collector-runs-title">采集角色运行状态</h3>
          <p>近 {{ windowHours }} 小时各数据采集模块的执行次数、写入行数与最近完成时间。</p>
        </div>
        <span v-if="collectorHealth" class="observed-at" data-numeric>
          观测时间：{{ formatTime(collectorHealth.observed_at) }}
        </span>
      </div>

      <p v-if="collectorError" class="card-error" role="alert">{{ collectorError }}</p>
      <div v-else class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>采集模块</th>
              <th>状态</th>
              <th>运行次数</th>
              <th>写入行数</th>
              <th>最近完成</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="run in collectorHealth?.runs || []" :key="`${run.family}-${run.status}`">
              <td>{{ familyNames[run.family] || run.family }}</td>
              <td>
                <span class="badge" :class="statusTone(run.status)">
                  {{ statusLabels[run.status] || run.status }}
                </span>
              </td>
              <td data-numeric>{{ Number(run.runs || 0).toLocaleString() }}</td>
              <td data-numeric>{{ Number(run.reported_rows || 0).toLocaleString() }}</td>
              <td data-numeric>{{ formatTime(run.last_completed_at) }}</td>
            </tr>
            <tr v-if="!loading && (!collectorHealth || !collectorHealth.runs.length)">
              <td colspan="5" class="empty">近 {{ windowHours }} 小时暂无采集运行记录。</td>
            </tr>
            <tr v-if="loading && !collectorHealth">
              <td colspan="5" class="empty">正在读取采集观测数据…</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div
        v-if="collectorHealth && (collectorHealth.fundamentals_queue.configured || collectorHealth.technical_queue.configured)"
        class="queue-details"
      >
        <div v-if="collectorHealth.fundamentals_queue.configured" class="queue-box">
          <div class="queue-box-head">
            <strong>基本面 / 公司队列明细</strong>
            <small data-numeric>最近成功：{{ formatTime(collectorHealth.fundamentals_queue.last_success_at) }}</small>
          </div>
          <div class="chip-row">
            <span
              v-for="(count, state) in collectorHealth.fundamentals_queue.tasks || {}"
              :key="'f-' + state"
              class="state-chip"
              data-numeric
            >
              {{ statusLabels[state] || state }}：{{ count.toLocaleString() }}
            </span>
            <span v-if="!Object.keys(collectorHealth.fundamentals_queue.tasks || {}).length" class="empty-chip">
              暂无排队任务
            </span>
          </div>
        </div>

        <div v-if="collectorHealth.technical_queue.configured" class="queue-box">
          <div class="queue-box-head">
            <strong>技术面 / 行情队列明细</strong>
            <small data-numeric>最近成功：{{ formatTime(collectorHealth.technical_queue.last_success_at) }}</small>
          </div>
          <div class="chip-row">
            <span
              v-for="(count, state) in collectorHealth.technical_queue.tasks || {}"
              :key="'t-' + state"
              class="state-chip"
              data-numeric
            >
              {{ statusLabels[state] || state }}：{{ count.toLocaleString() }}
            </span>
            <span v-if="!Object.keys(collectorHealth.technical_queue.tasks || {}).length" class="empty-chip">
              暂无排队任务
            </span>
          </div>
        </div>
      </div>

      <p v-if="collectorHealth?.note" class="obs-note">{{ formatCollectorNote(collectorHealth.note) }}</p>
    </section>

    <section class="panel-card" aria-labelledby="maintenance-ops-title">
      <div class="panel-head">
        <div>
          <h3 id="maintenance-ops-title">数据治理与手动维护</h3>
          <p>按需手动触发交易所退市核对或跨源历史新闻去重归并（不影响现有行情与首发时间）。</p>
        </div>
        <div class="toolbar">
          <button type="button" class="refresh-btn" :disabled="!!maintenanceBusy" @click="runMaintenance('delist')">
            <RefreshCw :size="14" :class="{ spin: maintenanceBusy === 'delist' }" aria-hidden="true" />
            {{ maintenanceBusy === 'delist' ? '核对中…' : '立即核对退市名单' }}
          </button>
          <button type="button" class="refresh-btn" :disabled="!!maintenanceBusy" @click="runMaintenance('dedupe')">
            <RefreshCw :size="14" :class="{ spin: maintenanceBusy === 'dedupe' }" aria-hidden="true" />
            {{ maintenanceBusy === 'dedupe' ? '归并中…' : '清理跨源重复新闻' }}
          </button>
        </div>
      </div>
      <p v-if="maintenanceNotice" class="maint-ok" role="status">{{ maintenanceNotice }}</p>
      <p v-if="maintenanceError" class="card-error" role="alert">{{ maintenanceError }}</p>
    </section>
  </div>
</template>

<style scoped>
.obs-stack { display: flex; flex-direction: column; gap: 16px; }
.section-bar { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; flex-wrap: wrap; }
h2 { margin: 0; font-size: 20px; line-height: 1.35; font-weight: 650; }
h3 { margin: 0; font-size: 15px; line-height: 1.4; font-weight: 600; }
p, small { margin: 0; color: var(--color-text-secondary, #787b86); }
.section-bar p { margin-top: 3px; font-size: 13px; }
.toolbar { display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.window-pills {
  display: inline-flex; padding: 2px; border-radius: 8px;
  border: 1px solid var(--color-border, #787b8640);
  background: color-mix(in srgb, var(--color-text-primary, #131722) 4%, transparent);
}
.window-pill {
  border: 0; border-radius: 6px; padding: 5px 10px; background: transparent;
  color: var(--color-text-secondary, #787b86); font: inherit; font-size: 12.5px; cursor: pointer;
}
.window-pill.active {
  background: var(--color-bg-primary, #fff); color: var(--color-text-primary, #131722);
  font-weight: 600; box-shadow: 0 1px 2px rgb(0 0 0 / 0.14);
}
.refresh-btn {
  display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px;
  border: 1px solid var(--color-border, #787b8655); border-radius: 8px;
  background: transparent; color: inherit; font: inherit; font-size: 13px; cursor: pointer;
}
.refresh-btn:hover:enabled { background: color-mix(in srgb, var(--color-text-primary, #131722) 6%, transparent); }
.refresh-btn:disabled, .window-pill:disabled { opacity: .5; cursor: not-allowed; }
.spin { animation: obs-spin .85s linear infinite; }
@keyframes obs-spin { to { transform: rotate(360deg); } }

.metric-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.status-card, .panel-card {
  border: 1px solid var(--color-border, #787b8638);
  border-radius: 14px; padding: 18px 20px;
  background: var(--color-bg-primary, #fff);
}
.card-top { display: flex; align-items: center; gap: 8px; margin-bottom: 14px; }
.card-top h3 { flex: 1; min-width: 0; }
.card-icon {
  display: grid; place-items: center; width: 30px; height: 30px; border-radius: 8px; flex-shrink: 0;
  background: color-mix(in srgb, var(--color-text-primary, #131722) 7%, transparent);
  color: var(--color-text-primary, #131722);
}
.badge {
  display: inline-flex; align-items: center; gap: 4px; padding: 3px 8px; border-radius: 999px;
  font-size: 12px; font-weight: 500; white-space: nowrap;
}
.badge.ok { color: #089981; background: color-mix(in srgb, #089981 14%, transparent); }
.badge.warn { color: #e69500; background: color-mix(in srgb, #ff9800 16%, transparent); }
.badge.err { color: #f23645; background: color-mix(in srgb, #f23645 14%, transparent); }
.badge.muted {
  color: var(--color-text-secondary, #787b86);
  background: color-mix(in srgb, var(--color-text-primary, #131722) 7%, transparent);
}
.kv-list { display: flex; flex-direction: column; gap: 8px; margin: 0; }
.kv-list > div { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; font-size: 13px; }
dt { color: var(--color-text-secondary, #787b86); flex-shrink: 0; }
dd { margin: 0; font-weight: 500; text-align: right; word-break: break-word; }
.text-ok { color: #089981; }
.text-err { color: #f23645; }
.card-hint { font-size: 12.5px; line-height: 1.55; }
.card-hint code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 11.5px; padding: 1px 5px; border-radius: 4px;
  background: color-mix(in srgb, var(--color-text-primary, #131722) 8%, transparent);
}
.card-error { font-size: 13px; color: #f23645; }
.maint-ok { font-size: 13px; color: #089981; }

.panel-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
.panel-head h3 { font-size: 16px; }
.panel-head p { margin-top: 2px; font-size: 13px; }
.observed-at { font-size: 12px; color: var(--color-text-secondary, #787b86); }
.table-wrap { overflow: auto; }
table { border-collapse: collapse; width: 100%; text-align: left; white-space: nowrap; font-size: 13.5px; }
td, th { padding: 10px 8px; border-bottom: 1px solid var(--color-border, #787b862c); }
th { color: var(--color-text-secondary, #787b86); font-weight: 500; font-size: 12.5px; }
.empty { text-align: center; color: var(--color-text-secondary, #787b86); padding: 24px 8px; }

.queue-details { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-top: 16px; }
.queue-box {
  padding: 12px 14px; border-radius: 10px;
  border: 1px solid var(--color-border, #787b8630);
  background: color-mix(in srgb, var(--color-text-primary, #131722) 3%, transparent);
}
.queue-box-head { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
.queue-box-head strong { font-size: 13px; font-weight: 600; }
.queue-box-head small { font-size: 11.5px; }
.chip-row { display: flex; flex-wrap: wrap; gap: 6px; }
.state-chip {
  padding: 3px 9px; border-radius: 6px; font-size: 12px;
  background: var(--color-bg-primary, #fff);
  border: 1px solid var(--color-border, #787b8638);
}
.empty-chip { font-size: 12px; color: var(--color-text-secondary, #787b86); }
.obs-note { margin-top: 12px; font-size: 12px; }

@media (max-width: 900px) {
  .metric-grid { grid-template-columns: minmax(0, 1fr); }
  .queue-details { grid-template-columns: minmax(0, 1fr); }
}
</style>

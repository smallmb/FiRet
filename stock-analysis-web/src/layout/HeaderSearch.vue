<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Search, Star, X } from '@lucide/vue'
import { DialogClose, DialogContent, DialogOverlay, DialogPortal, DialogRoot, DialogTitle } from 'reka-ui'
import { searchStocks } from '../modules/stocks/searchStocks'
import { headerSuggestions } from './header-data'

const emit = defineEmits<{ close: [] }>()
const route = useRoute()
const router = useRouter()
const listHost = ref<HTMLElement>()
const input = ref<HTMLInputElement>()
const term = ref('')
const busy = ref(false)
const error = ref(false)
const active = ref(0)
const favorites = ref<string[]>([])

interface Result { symbol: string; code: string; name: string; sector?: string; industry?: string }
const remote = ref<Result[]>([])
const onlyFavorites = ref(false)
const inStockNews = computed(() => /^\/symbols\/[^/]+\/news/.test(route.path))
const results = computed<Result[]>(() => {
  const query = term.value.trim().toLowerCase()
  const local = headerSuggestions.filter(item => [item.name, item.code, item.symbol].join(' ').toLowerCase().includes(query))
  const seen = new Set<string>()
  return [...remote.value, ...local].filter(item => {
    if (seen.has(item.symbol)) return false
    seen.add(item.symbol)
    return !onlyFavorites.value || isSaved(item.symbol)
  })
})

let abort: AbortController | undefined
let debounce: ReturnType<typeof setTimeout> | undefined
let revision = 0

function readFavorites() {
  try {
    const data: unknown = JSON.parse(localStorage.getItem('replica-favorites') || '[]')
    favorites.value = Array.isArray(data) ? data.filter((item): item is string => typeof item === 'string') : []
  } catch {
    favorites.value = []
  }
}

function isSaved(symbol: string) {
  return favorites.value.some(item => [symbol, symbol.replace(':', '-'), symbol.split(':')[1]].includes(item))
}

function toggleSaved(symbol: string) {
  const next = favorites.value.filter(item => ![symbol, symbol.replace(':', '-'), symbol.split(':')[1]].includes(item))
  if (!isSaved(symbol)) next.push(symbol)
  favorites.value = next
  try {
    localStorage.setItem('replica-favorites', JSON.stringify(next))
    window.dispatchEvent(new StorageEvent('storage', { key: 'replica-favorites', newValue: JSON.stringify(next) }))
  } catch {
    /* 存储被禁用时仍保留本次搜索中的选中状态。 */
  }
}

// 搜索请求防抖并取消旧响应；本地入口和接口结果按证券代码去重。
watch(term, () => {
  active.value = 0
  remote.value = []
  error.value = false
  abort?.abort()
  if (debounce) clearTimeout(debounce)
  const query = term.value.trim()
  if (!query) { busy.value = false; return }
  busy.value = true
  const current = ++revision
  debounce = setTimeout(async () => {
    const controller = new AbortController()
    abort = controller
    try {
      const responses = await searchStocks(query, controller.signal)
      if (current !== revision || controller.signal.aborted) return
      remote.value = responses.flatMap(result => result.status === 'fulfilled' ? result.value : [])
      error.value = responses.every(result => result.status === 'rejected')
    } catch {
      if (!controller.signal.aborted) error.value = true
    } finally {
      if (current === revision) busy.value = false
    }
  }, 250)
})

function close() { emit('close') }
function choose(result: Result) {
  close()
  void router.push(`/symbols/${result.symbol.replace(':', '-')}${inStockNews.value ? '/news' : ''}`)
}
function keys(event: KeyboardEvent) {
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault()
    active.value = (active.value + (event.key === 'ArrowDown' ? 1 : -1) + results.value.length) % Math.max(1, results.value.length)
    void nextTick(() => listHost.value?.querySelector(`[data-result-index="${active.value}"]`)?.scrollIntoView({ block: 'nearest' }))
  } else if (event.key === 'Enter') {
    const result = results.value[active.value]
    if (result) { event.preventDefault(); choose(result) }
  }
}

onMounted(async () => {
  readFavorites()
  window.addEventListener('storage', readFavorites)
  await nextTick()
  input.value?.focus()
})
onBeforeUnmount(() => {
  revision++
  abort?.abort()
  if (debounce) clearTimeout(debounce)
  window.removeEventListener('storage', readFavorites)
})
</script>
<template>
  <DialogRoot :open="true" @update:open="open => { if (!open) close() }">
    <DialogPortal>
      <DialogOverlay class="firet-dialog-overlay" />
      <DialogContent class="firet-dialog-content native-header-search" aria-describedby="">
        <div class="search-dialog-head">
          <DialogTitle as="h2">搜索品种</DialogTitle>
          <DialogClose class="dialog-close-btn" aria-label="关闭"><X :size="18" aria-hidden="true" /></DialogClose>
        </div>
        <div class="search-input-wrap">
          <Search :size="16" class="search-input-icon" aria-hidden="true" />
          <input
            ref="input"
            v-model="term"
            :placeholder="inStockNews ? '输入股票名称或代码' : '搜索股票、指数或代码'"
            aria-label="搜索市场"
            role="combobox"
            aria-autocomplete="list"
            aria-controls="header-search-results"
            :aria-expanded="true"
            :aria-activedescendant="`header-search-result-${active}`"
            @keydown="keys"
          />
        </div>
        <div class="search-filter-row">
          <button type="button" class="saved-filter" :aria-pressed="onlyFavorites" @click="onlyFavorites = !onlyFavorites">
            <Star :size="13" :fill="onlyFavorites ? 'currentColor' : 'none'" aria-hidden="true" />
            <span>自选股</span>
          </button>
        </div>
        <div ref="listHost" id="header-search-results" class="native-search-results" role="listbox" :aria-busy="busy">
          <div
            v-for="(item, index) in results"
            :id="`header-search-result-${index}`"
            :key="item.symbol"
            class="native-search-row"
            :class="{ selected: active === index }"
            role="option"
            :aria-selected="active === index"
            :data-result-index="index"
            @mouseenter="active = index"
          >
            <button type="button" class="native-search-result" @click="choose(item)">
              <strong>{{ item.code }}</strong>
              <span>
                {{ item.name }}
                <small v-if="item.sector || item.industry">{{ [item.sector, item.industry].filter(Boolean).join(' / ') }}</small>
              </span>
              <small>{{ item.symbol.split(':')[0] }}</small>
            </button>
            <button
              type="button"
              class="save-result"
              :aria-label="isSaved(item.symbol) ? '移出自选股' : '加入自选股'"
              :aria-pressed="isSaved(item.symbol)"
              @click="toggleSaved(item.symbol)"
            >
              <Star :size="17" :fill="isSaved(item.symbol) ? 'currentColor' : 'none'" aria-hidden="true" />
            </button>
          </div>
          <p v-if="!results.length">{{ busy ? '正在搜索…' : error ? '搜索失败，请重试' : '未找到相关品种' }}</p>
        </div>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
<style>
.firet-dialog-overlay {
  position: fixed;
  inset: 0;
  z-index: 7000;
  background: rgb(0 0 0 / 0.55);
  backdrop-filter: blur(3px);
}
.firet-dialog-content {
  position: fixed;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  z-index: 7010;
  box-sizing: border-box;
  border: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 14%, transparent);
  border-radius: 14px;
  background: var(--color-bg-primary, #fff);
  color: var(--color-text-primary, #131722);
  box-shadow: 0 20px 56px rgb(0 0 0 / 0.32);
  outline: none;
}
html[data-theme="dark"] .firet-dialog-content {
  background: #141720;
  border-color: rgb(255 255 255 / 0.14);
}
.native-header-search {
  width: min(640px, calc(100vw - 32px));
  padding: 20px 22px;
  font-family: inherit;
}
.search-dialog-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}
.search-dialog-head h2 {
  font-size: 20px;
  font-weight: 600;
  margin: 0;
}
.dialog-close-btn {
  display: inline-grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-text-secondary, #787b86);
  cursor: pointer;
}
.dialog-close-btn:hover {
  background: var(--control-hover, #f0f0f0);
  color: var(--color-text-primary);
}
.search-input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}
.search-input-icon {
  position: absolute;
  left: 12px;
  color: var(--color-text-secondary, #787b86);
  pointer-events: none;
}
.search-input-wrap input {
  width: 100%;
  box-sizing: border-box;
  height: 42px;
  padding: 0 14px 0 38px;
  border: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 18%, transparent);
  border-radius: 10px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 15px;
  outline: none;
}
.search-input-wrap input:focus {
  border-color: #2962ff;
}
.search-filter-row {
  margin-top: 10px;
}
.saved-filter {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border: 0;
  background: var(--control-hover, #f0f0f0);
  color: inherit;
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 13px;
  cursor: pointer;
}
.saved-filter[aria-pressed="true"] {
  color: #2962ff;
  background: color-mix(in srgb, #2962ff 14%, transparent);
}
.native-search-results {
  max-height: 54vh;
  overflow: auto;
  margin-top: 12px;
}
.native-search-row {
  display: flex;
  border-radius: 8px;
}
.native-search-row:hover,
.native-search-row.selected {
  background: var(--control-hover, #f0f0f0);
}
.native-search-result {
  display: flex;
  align-items: center;
  gap: 16px;
  flex: 1;
  min-width: 0;
  text-align: left;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  padding: 11px 12px;
  cursor: pointer;
}
.native-search-result strong {
  font-size: 14px;
  min-width: 72px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.native-search-result span {
  font-size: 15px;
  flex: 1;
  min-width: 0;
}
.native-search-result small {
  font-size: 12px;
  color: var(--color-text-secondary, #787b86);
  display: block;
  margin-top: 2px;
}
.save-result {
  display: inline-grid;
  place-items: center;
  width: 40px;
  flex-shrink: 0;
  border: 0;
  background: none;
  color: var(--color-text-secondary, #787b86);
  cursor: pointer;
}
.save-result[aria-pressed="true"] {
  color: #f7b731;
}
.native-search-results > p {
  font-size: 14px;
  color: var(--color-text-secondary, #787b86);
  padding: 20px 12px;
  margin: 0;
}
@media (max-width: 600px) {
  .native-header-search { padding: 16px 14px; }
  .native-search-result { gap: 8px; padding: 10px 6px; }
  .native-search-result strong { min-width: 58px; }
  .native-search-result span { font-size: 14px; }
  .native-search-result > small { display: none; }
}
</style>

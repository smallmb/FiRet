<script setup lang="ts">
import { computed, ref } from 'vue'
import {
  DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRoot, DropdownMenuTrigger,
} from 'reka-ui'
import { Archive, ArchiveRestore, ChevronDown, Copy, Ellipsis, MessageSquare, MessageSquarePlus, Search, Trash2, X } from '@lucide/vue'
import type { CopilotSession } from './copilot-sessions'

const props = defineProps<{ sessions: CopilotSession[]; activeId?: string; error: string }>()
const emit = defineEmits<{
  select: [id: string]; newSession: []; close: []
  archive: [id: string, archived: boolean]; remove: [id: string]
}>()
const search = ref('')
const showArchived = ref(false)
const deleteTarget = ref<CopilotSession>()
const visibleId = ref('')
async function copyId(id: string) {
  visibleId.value = id
  try { await navigator.clipboard.writeText(id) } catch { /* 仍在列表下方显示编号，便于手动复制。 */ }
}
const filtered = computed(() => props.sessions.filter(item =>
  (item.title || '新会话').toLowerCase().includes(search.value.trim().toLowerCase())))
const regular = computed(() => filtered.value.filter(item => !item.archived))
const archived = computed(() => filtered.value.filter(item => item.archived))
function confirmDelete() {
  if (!deleteTarget.value) return
  emit('remove', deleteTarget.value.id)
  deleteTarget.value = undefined
}
</script>

<template>
  <aside class="history-rail" aria-label="历史会话">
    <div class="rail-brand">
      <strong>历史会话</strong>

        <button data-cursor-hint="新建会话" aria-description="新建会话" class="rail-action" aria-label="新建会话" @click="emit('newSession')"><MessageSquarePlus :size="17" /></button>


        <button data-cursor-hint="关闭会话列表" aria-description="关闭会话列表" class="rail-action" aria-label="关闭会话列表" @click="emit('close')"><X :size="17" /></button>

    </div>
    <div class="rail-history">
      <label class="search"><Search :size="15" /><input v-model="search" type="search" placeholder="搜索对话" aria-label="搜索对话" /></label>
      <div class="history-list">
        <span class="rail-label">最近对话</span>
        <div v-for="item in regular" :key="item.id" class="history-row" :class="{ active: item.id === activeId }">
          <button class="history-item" @click="emit('select', item.id)"><MessageSquare :size="15" /><span>{{ item.title || '新会话' }}</span></button>
          <DropdownMenuRoot>
            <DropdownMenuTrigger class="more" aria-label="会话操作"><Ellipsis :size="17" /></DropdownMenuTrigger>
            <DropdownMenuPortal>
              <DropdownMenuContent class="session-menu" :side-offset="5" align="end">
                <DropdownMenuItem @select="emit('archive', item.id, true)"><Archive :size="15" />归档会话</DropdownMenuItem>
                <DropdownMenuItem @select="copyId(item.id)"><Copy :size="15" />会话 ID</DropdownMenuItem>
                <DropdownMenuItem class="delete-item" @select="deleteTarget = item"><Trash2 :size="15" />删除会话</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenuPortal>
          </DropdownMenuRoot>
        </div>
        <p v-if="!regular.length" class="empty">{{ search ? '没有匹配的对话' : '暂无对话记录' }}</p>
        <button class="archive-toggle" :aria-expanded="showArchived || !!search" @click="showArchived = !showArchived">
          <Archive :size="15" />已归档 · {{ archived.length }}<ChevronDown :size="15" :class="{ rotated: showArchived }" />
        </button>
        <template v-if="showArchived || search">
          <div v-for="item in archived" :key="item.id" class="history-row" :class="{ active: item.id === activeId }">
            <button class="history-item" @click="emit('select', item.id)"><MessageSquare :size="15" /><span>{{ item.title || '新会话' }}</span></button>
            <DropdownMenuRoot>
              <DropdownMenuTrigger class="more" aria-label="会话操作"><Ellipsis :size="17" /></DropdownMenuTrigger>
              <DropdownMenuPortal>
                <DropdownMenuContent class="session-menu" :side-offset="5" align="end">
                  <DropdownMenuItem @select="emit('archive', item.id, false)"><ArchiveRestore :size="15" />恢复会话</DropdownMenuItem>
                  <DropdownMenuItem @select="copyId(item.id)"><Copy :size="15" />会话 ID</DropdownMenuItem>
                  <DropdownMenuItem class="delete-item" @select="deleteTarget = item"><Trash2 :size="15" />删除会话</DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenuPortal>
            </DropdownMenuRoot>
          </div>
        </template>
      </div>
      <p v-if="visibleId" class="session-id">会话 ID · {{ visibleId }}</p>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
    </div>
    <div v-if="deleteTarget" class="confirm-layer">
      <div class="confirm" role="alertdialog" aria-modal="true" aria-label="删除会话">
        <strong>删除会话？</strong>
        <p>「{{ deleteTarget.title || '新会话' }}」及其消息将永久删除。</p>
        <div><button @click="deleteTarget = undefined">取消</button><button class="danger" @click="confirmDelete">删除</button></div>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.history-rail { position: absolute; inset: 0; z-index: 4; min-height: 0; display: flex; flex-direction: column; background: var(--ai-bg); }
.rail-brand { display: flex; align-items: center; gap: 5px; height: var(--copilot-toolbar-height, 49px); flex: none; padding: 0 12px; border-bottom: 1px solid var(--ai-border); }
.rail-brand strong { flex: 1; font-size: 14px; }
.rail-action, .more { display: grid; place-items: center; width: 28px; height: 28px; border: 0; border-radius: 7px; color: var(--ai-muted); background: none; cursor: pointer; }
.rail-action:hover, .more:hover, .history-row:hover, .history-row.active, .archive-toggle:hover { background: var(--ai-hover); color: var(--ai-text); }
.rail-history { display: flex; flex: 1; flex-direction: column; min-height: 0; padding: 14px 10px; }
.search { display: flex; align-items: center; gap: 6px; color: var(--ai-muted); padding: 7px; border: 1px solid var(--ai-border); border-radius: 8px; margin-bottom: 10px; }
.search input { width: 100%; min-width: 0; border: 0; outline: 0; background: none; color: var(--ai-text); font: inherit; font-size: 12px; }
.history-list { overflow: auto; min-height: 0; overscroll-behavior: contain; scrollbar-width: none; }
.history-list::-webkit-scrollbar { display: none; }
.rail-label, .empty { display: block; color: var(--ai-muted); font-size: 11px; padding: 5px; }
.history-row { display: flex; align-items: center; border-radius: 8px; }
.history-item, .archive-toggle { display: flex; align-items: center; gap: 8px; border: 0; background: none; color: var(--ai-text); cursor: pointer; }
.history-item { flex: 1; min-width: 0; text-align: left; padding: 9px 6px; font-size: 13px; }
.history-item svg, .more { flex: none; color: var(--ai-muted); }
.history-item span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.archive-toggle { width: 100%; margin-top: 12px; padding: 8px 6px; border-radius: 7px; color: var(--ai-muted); font-size: 12px; }
.archive-toggle svg:last-child { margin-left: auto; transition: transform .2s; }
.rotated { transform: rotate(180deg); }
/* 菜单由组件库传送到页面根节点，样式需在全局生效。 */
:global(.session-menu) { z-index: 2100; min-width: 136px; padding: 5px; border: 1px solid #787b8640; border-radius: 9px; background: var(--color-bg-primary, #fff); color: var(--color-text-primary, #222); box-shadow: 0 6px 18px #0003; }
:global(.session-menu [data-reka-collection-item]) { display: flex; align-items: center; gap: 8px; padding: 8px 9px; border-radius: 5px; cursor: pointer; outline: none; font-size: 13px; }
:global(.session-menu [data-highlighted]) { background: #787b8625; }
:global(.session-menu .delete-item) { color: #e34c58; }
.confirm-layer { position: absolute; inset: 0; z-index: 5; display: grid; place-items: center; padding: 18px; background: #0005; }
.confirm { padding: 18px; width: min(100%, 300px); box-sizing: border-box; border: 1px solid var(--ai-border); border-radius: 12px; background: var(--ai-bg); color: var(--ai-text); }
.confirm p { font-size: 13px; overflow-wrap: anywhere; }
.confirm div { display: flex; justify-content: flex-end; gap: 8px; }
.confirm button { border: 1px solid var(--ai-border); border-radius: 7px; padding: 6px 12px; background: transparent; color: inherit; cursor: pointer; }
.confirm .danger, .error { color: #e34c58; }
.error { font-size: 12px; }
.session-id { color: var(--ai-muted); font-size: 11px; overflow-wrap: anywhere; user-select: all; }
</style>

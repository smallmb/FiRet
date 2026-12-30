<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import type { UIMessage } from 'ai'
import type { CopilotContext } from '../../copilot/copilot-state'
import CopilotRuntime from './CopilotRuntime.vue'
import {
  archiveSession, deleteSession, listSessions, readSession, type CopilotSession,
} from './copilot-sessions'

defineProps<{ context: CopilotContext; overlay: boolean }>()
defineEmits<{ close: []; toggleOverlay: [] }>()
const sessions = ref<CopilotSession[]>([])
const threadId = ref<string>(crypto.randomUUID())
const messages = ref<UIMessage[]>([])
const ready = ref(false)
// 历史列表由面板持有，删除当前会话后仍可继续管理其他会话。
const historyOpen = ref(false)
const storageError = ref('')
const jumpRequest = ref(0)
const session = computed(() => sessions.value.find(item => item.id === threadId.value))
let selection = 0
let poll: ReturnType<typeof setTimeout> | undefined
let pendingSince = 0

// 标题由后端异步生成，短时间刷新列表即可获取结果。
async function refresh() {
  try {
    sessions.value = await listSessions()
    storageError.value = ''
    if (sessions.value.some(item => !item.title)) {
      if (!pendingSince) pendingSince = Date.now()
      if (Date.now() - pendingSince < 30000) {
        clearTimeout(poll)
        poll = setTimeout(() => void refresh(), 1500)
      }
    } else {
      pendingSince = 0
      clearTimeout(poll)
    }
  } catch (error) {
    storageError.value = error instanceof Error ? error.message : '无法读取会话记录。'
  }
}
function newSession() {
  selection++
  threadId.value = crypto.randomUUID()
  messages.value = []
  ready.value = true
  storageError.value = ''
}
async function select(id: string) {
  const current = ++selection
  // 选择当前会话时保留运行中的消息，仅请求滚动到最新位置。
  if (ready.value && id === threadId.value) {
    jumpRequest.value++
    storageError.value = ''
    return
  }
  try {
    const result = await readSession(id)
    if (current !== selection) return
    messages.value = result.messages
    threadId.value = id
    ready.value = true
    storageError.value = ''
  } catch (error) {
    if (current === selection) storageError.value = error instanceof Error ? error.message : '无法打开会话。'
  }
}
async function archive(id: string, archived: boolean) {
  try {
    await archiveSession(id, archived)
    await refresh()
  } catch (error) {
    storageError.value = error instanceof Error ? error.message : '归档失败。'
  }
}
async function remove(id: string) {
  try {
    await deleteSession(id)
    if (threadId.value === id) newSession()
    await refresh()
  } catch (error) {
    storageError.value = error instanceof Error ? error.message : '删除失败。'
  }
}
onMounted(async () => {
  await refresh()
  const latest = sessions.value.find(item => !item.archived)
  if (latest) await select(latest.id)
  ready.value = true
})
onBeforeUnmount(() => { clearTimeout(poll); selection++ })
</script>

<template>
  <CopilotRuntime v-if="ready" :key="threadId" :context="context" :overlay="overlay"
    :history-open="historyOpen" @history="historyOpen = $event"
    :thread-id="threadId" :messages="messages" :session="session" :sessions="sessions" :storage-error="storageError"
    :jump-request="jumpRequest"
    @close="$emit('close')" @toggle-overlay="$emit('toggleOverlay')" @new-session="newSession"
    @select="select" @saved="refresh" @archive="archive" @remove="remove" />
  <section v-else class="copilot loading" aria-label="正在加载会话">
    <button aria-label="关闭 AI 助手" @click="$emit('close')">×</button>
  </section>
</template>

<style scoped>
.loading { display: flex; justify-content: flex-end; padding: 12px; background: var(--color-bg-primary); }
</style>

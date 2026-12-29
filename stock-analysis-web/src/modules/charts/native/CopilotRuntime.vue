<script setup lang="ts">
import { onMounted, provide, reactive, ref, watch } from 'vue'
import type { UIMessage } from 'ai'
import { AuiConfig, AuiProvider } from '@assistant-ui/vue'
import { createSuggestionAdapter, WebSpeechSynthesisAdapter } from '@assistant-ui/core'
import { AISDKChat, AssistantChatTransport } from '@assistant-ui/ai-sdk'
import { pageSnapshot, type CopilotContext } from '../../copilot/copilot-state'
import { createCopilotHistory, type CopilotSession } from './copilot-sessions'
import DockCopilotThread from './DockCopilotThread.vue'
import { copilotAttachments, messageSkillsKey, prepareCopilotBody, type CopilotSkill } from './copilot-input'
import { loadReasoningEffort, saveReasoningEffort } from './copilot-reasoning'

const props = defineProps<{
  context: CopilotContext; overlay: boolean; threadId: string; messages: UIMessage[]; historyOpen: boolean
  session?: CopilotSession; sessions: CopilotSession[]; storageError: string
}>()
const emit = defineEmits<{
  close: []; toggleOverlay: []; newSession: []; select: [id: string]; saved: []; history: [open: boolean]
  archive: [id: string, archived: boolean]; remove: [id: string]
}>()
const error = ref('')
const skillId = ref('')
const skills = ref<CopilotSkill[]>([])
const skillsFailed = ref(false)
const messageSkills = reactive(new Map<string, string>())
provide(messageSkillsKey, messageSkills)
// 技能目录同时供菜单与建议组件使用。
onMounted(async () => {
  try {
    const response = await fetch('/api/v1/copilot/skills')
    if (!response.ok) throw new Error()
    skills.value = (await response.json() as { skills: CopilotSkill[] }).skills
  } catch { skillsFailed.value = true }
})
const reasoningEffort = ref(loadReasoningEffort())
watch(reasoningEffort, saveReasoningEffort)
// 每个会话使用独立的 SDK 运行时，恢复时直接传入已保存的消息。
const config = AuiConfig({ threads: AISDKChat({
  id: props.threadId, messages: props.messages,
  adapters: { attachments: copilotAttachments, history: createCopilotHistory(props.threadId, props.messages),
    suggestion: createSuggestionAdapter({
      count: 3, maxMessages: 10,
      instructions: '使用简体中文。根据最后一轮回答提出具体、有价值且不重复的后续问题。',
      async complete({ prompt, signal }) {
        const response = await fetch('/api/v1/copilot/suggestions', {
          method: 'POST', headers: { 'Content-Type': 'application/json', 'x-firet-copilot': '1' },
          body: JSON.stringify({ prompt }), signal,
        })
        if (!response.ok) throw new Error('生成后续问题失败。')
        return await response.json() as string[]
      },
    }),
    ...(typeof window.speechSynthesis !== 'undefined' ? { speech: new WebSpeechSynthesisAdapter() } : {}) },
  transport: new AssistantChatTransport({
    api: '/api/v1/assistant',
    headers: { 'x-firet-copilot': '1' },
    body: () => ({ thread_id: props.threadId, skill_id: skillId.value || undefined,
      reasoning_effort: reasoningEffort.value,
      ...('symbol' in props.context ? { chart: {
        symbol: props.context.symbol, name: props.context.name, timeframe: props.context.timeframe,
        currency: props.context.currency, sma20: props.context.sma20,
      } } : { page: pageSnapshot(props.context.path) }) }),
    fetch: async (input, init) => {
      error.value = ''
      // 请求发出时记录本轮选择，让用户消息立即显示技能名称。
      if (typeof init?.body === 'string') {
        const request = JSON.parse(init.body) as { trigger?: string; messages?: { id: string; role: string }[] }
        const last = request.messages?.at(-1)
        const skill = skills.value.find(item => item.id === skillId.value)
        if (request.trigger !== 'regenerate-message' && last?.role === 'user' && skill) {
          messageSkills.set(last.id, skill.name)
        }
      }
      const response = await fetch(input, { ...init,
        ...(typeof init?.body === 'string' ? { body: prepareCopilotBody(init.body) } : {}) })
      if (!response.ok) {
        const result = await response.json().catch(() => ({})) as { detail?: string }
        throw new Error(result.detail || '无法连接助手。')
      }
      emit('saved')
      return response
    },
  }),
  onFinish: () => emit('saved'),
  onError: cause => { error.value = cause.message },
}) })
</script>

<template>
  <AuiProvider :config="config">
    <DockCopilotThread :context="context" :overlay="overlay" :history-open="historyOpen" :error="error || storageError" :skill-id="skillId"
      :skills="skills" :skills-failed="skillsFailed"
      v-model:reasoning-effort="reasoningEffort"
      :session="session" :sessions="sessions"
      @skill="skillId = $event" @history="emit('history', $event)"
      @close="emit('close')" @toggle-overlay="emit('toggleOverlay')" @new-session="emit('newSession')"
      @select="emit('select', $event)" @archive="(id, archived) => emit('archive', id, archived)"
      @remove="emit('remove', $event)" />
  </AuiProvider>
</template>

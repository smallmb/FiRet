<script setup lang="ts">
import { computed } from 'vue'
import { AuiConfig, AuiProvider, SuggestionPrimitiveTitle, SuggestionPrimitiveTrigger,
  ThreadPrimitiveSuggestions, useAui, useAuiState } from '@assistant-ui/vue'
import { Suggestions } from '@assistant-ui/core/store'
import { Sparkles } from '@lucide/vue'
import type { CopilotContext } from '../../copilot/copilot-state'
import type { CopilotSkill } from './copilot-input'
import { starterPrompts } from './copilot-suggestions'

const props = defineProps<{ context: CopilotContext; skills: CopilotSkill[]; skillId: string; empty: boolean }>()
const aui = useAui()
const config = computed(() => {
  const selected = props.skills.find(skill => skill.id === props.skillId)
  // 只有新会话使用预设问题，回复后的建议由运行时提供。
  const prompts = selected ? [selected.default_prompt] : starterPrompts(props.context)
  return AuiConfig({ suggestions: Suggestions(prompts.filter(Boolean)) })
})
const hasFollowups = useAuiState(state => state.thread.suggestions.length > 0)
</script>

<template>
  <AuiProvider v-if="empty" :config="config" :extends="aui">
    <section class="suggestions welcome" aria-label="建议问题">
      <div class="welcome-heading">
        <Sparkles :size="22" />
        <strong>今天想先研究什么？</strong>
      </div>
      <div class="suggestion-list">
        <ThreadPrimitiveSuggestions>
          <SuggestionPrimitiveTrigger send class="suggestion"><SuggestionPrimitiveTitle /></SuggestionPrimitiveTrigger>
        </ThreadPrimitiveSuggestions>
      </div>
    </section>
  </AuiProvider>
  <section v-else-if="hasFollowups" class="suggestions" aria-label="后续问题">
    <div class="suggestion-list">
      <ThreadPrimitiveSuggestions>
        <SuggestionPrimitiveTrigger send class="suggestion"><SuggestionPrimitiveTitle /></SuggestionPrimitiveTrigger>
      </ThreadPrimitiveSuggestions>
    </div>
  </section>
</template>

<style scoped>
.suggestions { padding: 0 13px 12px; }
.welcome { flex: 1; display: flex; flex-direction: column; justify-content: center; min-height: 220px; padding-top: 60px; }
.welcome-heading { display: flex; align-items: center; flex-direction: column; gap: 12px; margin-bottom: 18px; color: var(--ai-text); }
.welcome-heading svg { color: var(--ai-accent); }
.suggestion-list { display: flex; flex-direction: column; gap: 6px; }
.suggestion { text-align: left; padding: 9px 11px; border: 1px solid var(--ai-border); border-radius: 11px; background: transparent; color: var(--ai-text); font: inherit; font-size: 13px; cursor: pointer; }
.suggestion:hover, .suggestion:focus-visible { background: var(--ai-hover); }
</style>

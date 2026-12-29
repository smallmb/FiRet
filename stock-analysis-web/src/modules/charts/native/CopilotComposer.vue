<script setup lang="ts">
import { computed, ref } from 'vue'
import { AuiIf, AttachmentPrimitiveName, AttachmentPrimitiveRemove, AttachmentPrimitiveRoot, AttachmentPrimitiveThumb,
  ComposerPrimitiveAttachmentDropzone, ComposerPrimitiveAttachments, ComposerPrimitiveCancel, ComposerPrimitiveInput,
  ComposerPrimitiveSend, useAui, useAuiEvent, useAuiState } from '@assistant-ui/vue'
import { ArrowUp, Sparkles, Square, X } from '@lucide/vue'
import type { CopilotContext } from '../../copilot/copilot-state'
import CopilotAddMenu from './CopilotAddMenu.vue'
import type { CopilotSkill } from './copilot-input'
import CopilotReasoningMenu from './CopilotReasoningMenu.vue'
import type { ReasoningEffort } from './copilot-reasoning'

const props = defineProps<{ context: CopilotContext; error: string; skillId: string; reasoningEffort: ReasoningEffort
  skills: CopilotSkill[]; skillsFailed: boolean }>()
const emit = defineEmits<{ skill: [id: string]; 'update:reasoningEffort': [value: ReasoningEffort] }>()
const attachmentError = ref('')
const selectedSkill = computed(() => props.skills.find(skill => skill.id === props.skillId))
const aui = useAui()
const attachmentCount = useAuiState(state => state.composer.attachments.length)
useAuiEvent('composer.attachmentAddError', ({ message }) => { attachmentError.value = message || '添加附件失败。' })
useAuiEvent('composer.attachmentAdd', () => { attachmentError.value = '' })

// 粘贴文件也走 SDK 的附件适配器。
function pasteFiles(event: ClipboardEvent) {
  const files = [...(event.clipboardData?.files || [])]
  if (!files.length) return
  event.preventDefault()
  if (files.length + attachmentCount.value > 3) { attachmentError.value = '最多添加 3 个附件。'; return }
  for (const file of files) void aui.composer.addAttachment(file)
}

</script>

<template>
  <div class="composer-wrap">
    <p v-if="error || attachmentError" class="error" role="alert">{{ attachmentError || error }}</p>
    <div class="composer-row">
      <CopilotAddMenu :skill-id="skillId" :skills="skills" :failed="skillsFailed" @skill="emit('skill', $event)" />
      <ComposerPrimitiveAttachmentDropzone class="composer-box">
        <div v-if="selectedSkill" class="skill-chip">
          <Sparkles :size="13" /> {{ selectedSkill.name }}
          <small v-if="!selectedSkill.configured">规则待配置</small>
          <button type="button" aria-label="移除技能" @click="emit('skill', '')"><X :size="13" /></button>
        </div>
        <div class="attachment-list">
          <ComposerPrimitiveAttachments>
            <AttachmentPrimitiveRoot class="attachment-chip">
              <AttachmentPrimitiveThumb class="attachment-type" />
              <span class="attachment-name"><AttachmentPrimitiveName /></span>
              <AttachmentPrimitiveRemove aria-label="移除附件"><X :size="13" /></AttachmentPrimitiveRemove>
            </AttachmentPrimitiveRoot>
          </ComposerPrimitiveAttachments>
        </div>
        <ComposerPrimitiveInput class="input" rows="1" aria-label="向 AI 助手提问"
          :placeholder="'symbol' in context ? '询问当前图表…' : '询问当前页面…'" @paste="pasteFiles" />
      </ComposerPrimitiveAttachmentDropzone>
      <!-- 发送与停止按钮独立于输入框。 -->
      <AuiIf :condition="state => state.thread.isRunning">
        <ComposerPrimitiveCancel data-cursor-hint="停止生成" aria-description="停止生成" class="send" aria-label="停止生成"><Square :size="13" /></ComposerPrimitiveCancel>
      </AuiIf>
      <AuiIf :condition="state => !state.thread.isRunning">
        <ComposerPrimitiveSend data-cursor-hint="发送" aria-description="发送" class="send" aria-label="发送"><ArrowUp :size="18" /></ComposerPrimitiveSend>
      </AuiIf>
    </div>
    <!-- 思考设置和页面信息位于输入框下方。 -->
    <div class="composer-bottom">
      <CopilotReasoningMenu :model-value="reasoningEffort" @update:model-value="emit('update:reasoningEffort', $event)" />
      <span class="dot" aria-hidden="true" />
      <span class="context">{{ 'symbol' in context ? context.symbol + ' · ' + context.timeframe : context.path }}</span>
    </div>
  </div>
</template>

<style scoped>
.composer-wrap { --composer-control-size: 36px; width: 100%; min-width: 0; }
/* 添加、输入和发送在单行时等高，输入换行后按钮保持底部对齐。 */
.composer-row { display: flex; align-items: flex-end; gap: 8px; }
.composer-box { position: relative; flex: 1; min-width: 0; box-sizing: border-box; min-height: var(--composer-control-size); border-radius: 20px; padding: 8px 14px; background: color-mix(in srgb, var(--ai-accent) 11%, var(--ai-bg)); }
.composer-box:focus-within { box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ai-accent) 65%, var(--ai-bg)); }
.composer-box[data-dragging] { box-shadow: inset 0 0 0 2px var(--ai-accent); }
.attachment-list { display: flex; flex-wrap: wrap; gap: 5px; }
.attachment-chip, .skill-chip { display: inline-flex; align-items: center; gap: 5px; padding: 4px 6px; border-radius: 7px; background: var(--ai-surface); font-size: 11px; }
.attachment-chip { max-width: 100%; margin-bottom: 6px; }
.attachment-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.attachment-type { color: var(--ai-muted); }
.attachment-chip button, .skill-chip button { display: grid; place-items: center; padding: 2px; border: 0; background: transparent; color: var(--ai-muted); cursor: pointer; }
.skill-chip { color: var(--ai-text); margin-bottom: 6px; font-size: 12px; font-weight: 600; }
.skill-chip > svg { color: var(--ai-accent); }
.input { display: block; width: 100%; min-height: 20px; max-height: 200px; padding: 0; field-sizing: content; box-sizing: border-box; resize: none; overflow-y: auto; background: transparent; color: var(--ai-text); border: 0; outline: 0; font: inherit; font-size: 15px; line-height: 20px; }
.input::placeholder { color: var(--ai-muted); }
.composer-bottom, .context { display: flex; align-items: center; }
.composer-bottom { gap: 7px; padding: 7px 2px 0; }
.context { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; gap: 6px; font-size: 11px; color: var(--ai-muted); }
.dot { flex: none; width: 7px; height: 7px; border-radius: 50%; background: var(--ai-accent); }
.send { flex: none; display: grid; place-items: center; width: var(--composer-control-size); height: var(--composer-control-size); border: 0; border-radius: 50%; background: var(--ai-accent); color: #fff; cursor: pointer; }
.send:disabled { opacity: .4; cursor: default; }
.error { color: #ef6464; font-size: 13px; margin: 0 0 8px; }
</style>

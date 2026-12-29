<script setup lang="ts">
import { ref } from 'vue'
import { ComposerPrimitiveAddAttachment, useAuiState } from '@assistant-ui/vue'
import { Check, ChevronLeft, ChevronRight, Paperclip, Plus, Sparkles } from '@lucide/vue'
import {
  DropdownMenuRoot, DropdownMenuTrigger, DropdownMenuPortal, DropdownMenuContent,
  DropdownMenuItem,
} from 'reka-ui'
import { skillCursorHint, type CopilotSkill } from './copilot-input'

defineProps<{ skillId: string; skills: CopilotSkill[]; failed: boolean }>()
const emit = defineEmits<{ skill: [id: string] }>()
const attachmentCount = useAuiState(state => state.composer.attachments.length)
const showSkills = ref(false)
const fileTrigger = ref<HTMLElement>()

// 文件选择期间保持 SDK 按钮挂载，菜单关闭后仍能接收选中的文件。
function openFiles() { fileTrigger.value?.querySelector('button')?.click() }
</script>

<template>
  <span ref="fileTrigger" hidden>
    <ComposerPrimitiveAddAttachment :multiple="false" :disabled="attachmentCount >= 3" />
  </span>
  <DropdownMenuRoot @update:open="open => { if (!open) showSkills = false }">
    <DropdownMenuTrigger as-child>
      <button class="add-button" type="button" aria-label="添加文件或技能"><Plus :size="17" /></button>
    </DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent class="copilot-add-menu" side="top" align="start" :side-offset="6">
        <template v-if="!showSkills">
          <DropdownMenuItem class="add-item" :disabled="attachmentCount >= 3" @select="openFiles">
            <Paperclip :size="16" /> 附加文件
          </DropdownMenuItem>
          <p class="menu-note">支持 DOCX、XLSX、XLS、PPTX、RTF、PDF、图片和文本，单个最大 3 MB</p>
          <DropdownMenuItem class="add-item" @select.prevent="showSkills = true">
            <Sparkles :size="16" /> 技能 <ChevronRight class="end" :size="15" />
          </DropdownMenuItem>
        </template>
        <template v-else>
          <DropdownMenuItem class="add-item" @select.prevent="showSkills = false"><ChevronLeft :size="15" /> 返回</DropdownMenuItem>
            <DropdownMenuItem v-for="skill in skills" :key="skill.id" class="add-item skill-item"
              :data-cursor-hint="skillCursorHint(skill)" :aria-description="skillCursorHint(skill)"
              @select="emit('skill', skill.id)">
              <span><strong>{{ skill.name }}</strong><small>{{ skill.description }}</small></span>
              <Check v-if="skillId === skill.id" class="end" :size="15" />
            </DropdownMenuItem>
          <p v-if="failed" class="menu-note">技能列表加载失败</p>
        </template>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>

<style scoped>
.add-button { flex: none; display: grid; place-items: center; width: var(--composer-control-size, 32px); height: var(--composer-control-size, 32px); border: 0; border-radius: 50%; background: var(--ai-surface); color: var(--ai-text); cursor: pointer; }
.add-button:hover, .add-button[data-state=open] { background: var(--ai-hover); color: var(--ai-text); }
:global(.copilot-add-menu) { z-index: 2001; box-sizing: border-box; width: min(260px, calc(100vw - 24px)); max-height: min(460px, 65vh); overflow-y: auto; overflow-x: hidden; padding: 5px; border: 1px solid var(--color-border, #787b8640); border-radius: 12px; background: var(--color-bg-primary); color: var(--color-text-primary); box-shadow: 0 8px 26px #0003; }
:global(.copilot-add-menu .add-item) { display: flex; align-items: center; gap: 10px; box-sizing: border-box; width: 100%; padding: 9px 10px; border: 0; border-radius: 7px; background: transparent; color: inherit; font: inherit; font-size: 13px; cursor: pointer; outline: none; }
:global(.copilot-add-menu .add-item[data-highlighted]), :global(.copilot-add-menu .add-item[data-state=open]) { background: #787b8626; }
:global(.copilot-add-menu .add-item[data-disabled]) { opacity: .45; pointer-events: none; }
:global(.copilot-add-menu .end) { margin-left: auto; }
:global(.copilot-add-menu .skill-item span) { display: grid; min-width: 0; gap: 3px; }
:global(.copilot-add-menu .skill-item strong) { font-weight: 600; }
:global(.copilot-add-menu .skill-item small), :global(.copilot-add-menu .menu-note) { color: var(--color-text-secondary); font-size: 11px; }
:global(.copilot-add-menu .menu-note) { padding: 0 10px 7px; line-height: 1.5; }
</style>

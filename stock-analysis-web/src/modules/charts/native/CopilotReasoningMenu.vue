<script setup lang="ts">
import { BrainCircuit, Check, ChevronDown } from '@lucide/vue'
import {
  DropdownMenuRoot, DropdownMenuTrigger, DropdownMenuPortal, DropdownMenuContent, DropdownMenuItem,
} from 'reka-ui'
import { reasoningOptions, type ReasoningEffort } from './copilot-reasoning'

defineProps<{ modelValue: ReasoningEffort }>()
const emit = defineEmits<{ 'update:modelValue': [value: ReasoningEffort] }>()
</script>

<template>
  <DropdownMenuRoot>
    <DropdownMenuTrigger as-child>
      <button type="button" class="reasoning-trigger" aria-label="模型思考强度">
        <BrainCircuit :size="15" /><span>{{ modelValue === 'auto' ? '思考' : reasoningOptions.find(o => o.value === modelValue)?.label }}</span>
        <ChevronDown :size="12" />
      </button>
    </DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent class="reasoning-menu" side="top" align="start" :side-offset="6">
        <div class="reasoning-heading">模型思考强度</div>
        <DropdownMenuItem v-for="option in reasoningOptions" :key="option.value" class="reasoning-option"
          @select="emit('update:modelValue', option.value)">
          <span><strong>{{ option.label }}</strong><small>{{ option.description }}</small></span>
          <Check v-if="modelValue === option.value" :size="15" />
        </DropdownMenuItem>
        <p class="reasoning-note">档位支持情况取决于模型服务。</p>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>

<style scoped>
.reasoning-trigger { display: inline-flex; align-items: center; gap: 3px; padding: 4px; border: 0; border-radius: 7px; background: transparent; color: var(--ai-muted); font: inherit; font-size: 11px; cursor: pointer; }
.reasoning-trigger:hover, .reasoning-trigger[data-state=open] { background: var(--ai-hover); color: var(--ai-text); }
:global(.reasoning-menu) { z-index: 2001; width: 210px; padding: 5px; border: 1px solid var(--color-border, #787b8640); border-radius: 12px; background: var(--color-bg-primary); color: var(--color-text-primary); box-shadow: 0 8px 26px #0003; }
:global(.reasoning-heading), :global(.reasoning-note) { padding: 7px 9px; font-size: 11px; color: var(--color-text-secondary); }
:global(.reasoning-note) { margin: 0; }
:global(.reasoning-option) { display: flex; align-items: center; justify-content: space-between; padding: 7px 9px; border-radius: 7px; outline: none; cursor: pointer; }
:global(.reasoning-option[data-highlighted]) { background: #787b8626; }
:global(.reasoning-option span) { display: grid; gap: 2px; }
:global(.reasoning-option strong) { font-size: 13px; font-weight: 600; }
:global(.reasoning-option small) { font-size: 11px; color: var(--color-text-secondary); }
</style>

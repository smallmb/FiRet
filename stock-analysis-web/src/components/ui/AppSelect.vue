<script setup lang="ts">
import { computed } from 'vue'
import { Check, ChevronDown } from '@lucide/vue'
import { SelectRoot, SelectTrigger, SelectValue, SelectIcon, SelectPortal, SelectContent,
  SelectViewport, SelectItem, SelectItemText, SelectItemIndicator } from 'reka-ui'

const props = defineProps<{ modelValue: string; label: string; options: { value: string; label: string }[] }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
// 组件库的选项值不能留空，编码后仍向表单返回原始值。
const selected = computed({
  get: () => props.options.some(option => option.value === props.modelValue) ? 'value:' + props.modelValue : undefined,
  set: (value: string) => emit('update:modelValue', value.slice(6)),
})
</script>

<template>
  <SelectRoot v-model="selected">
    <SelectTrigger class="select-trigger" :aria-label="label">
      <SelectValue :placeholder="'选择' + label" />
      <SelectIcon class="select-icon"><ChevronDown :size="16" /></SelectIcon>
    </SelectTrigger>
    <SelectPortal>
      <SelectContent class="firet-select-content" position="popper" :side-offset="5" align="start">
        <SelectViewport>
          <SelectItem v-for="option in options" :key="option.value" :value="'value:' + option.value" class="firet-select-item">
            <SelectItemText>{{ option.label }}</SelectItemText>
            <SelectItemIndicator class="firet-select-check"><Check :size="15" /></SelectItemIndicator>
          </SelectItem>
        </SelectViewport>
      </SelectContent>
    </SelectPortal>
  </SelectRoot>
</template>

<style scoped>
.select-trigger { display: flex; align-items: center; justify-content: space-between; gap: 8px; width: 100%; min-width: 0; height: 42px; box-sizing: border-box; padding: 0 12px; border: 1px solid var(--color-border, #787b8660); border-radius: 8px; background: transparent; color: inherit; font: inherit; font-weight: 400; cursor: pointer; }
.select-trigger:focus-visible { outline: 2px solid #5278ff; outline-offset: 1px; }
.select-icon { display: flex; color: var(--color-text-secondary, #787b86); }
</style>

<style>
/* 菜单通过组件库传送到页面根节点，样式需要在传送后仍然生效。 */
.firet-select-content { z-index: 2300; min-width: var(--reka-select-trigger-width); max-height: var(--reka-select-content-available-height); overflow: auto; padding: 4px; border: 1px solid #787b8640; border-radius: 10px; background: var(--color-bg-primary, #fff); color: var(--color-text-primary, #131722); box-shadow: 0 8px 24px #0003; }
.firet-select-item { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 8px 10px; border-radius: 6px; font-size: 14px; font-weight: 400; cursor: pointer; outline: none; }
.firet-select-item[data-highlighted] { background: color-mix(in srgb, var(--color-text-primary, #131722) 9%, transparent); }
.firet-select-check { display: flex; color: #5278ff; }
</style>

<script setup lang="ts">
import { copilotDisplayMode, type CopilotDisplayMode } from '../copilot/copilot-state'

const modes: { value: CopilotDisplayMode; title: string; description: string }[] = [
  { value: 'split', title: '侧边分栏', description: '页面与助手并排显示，打开和关闭时淡入淡出。' },
  { value: 'overlay', title: '浮层', description: '助手覆盖在页面右侧，保留原页面布局。' },
]
</script>

<template>
  <fieldset class="display-settings">
    <legend>AI 助手展示方式</legend>
    <p>设置全站助手的打开方式。窄屏下助手会覆盖页面。</p>
    <div class="options">
      <label v-for="mode in modes" :key="mode.value" class="option" :class="{ selected: copilotDisplayMode === mode.value }">
        <span class="preview" :class="mode.value" aria-hidden="true"><i /><i /></span>
        <span class="option-title"><input v-model="copilotDisplayMode" type="radio" name="copilot-display" :value="mode.value" />{{ mode.title }}</span>
        <small>{{ mode.description }}</small>
      </label>
    </div>
  </fieldset>
</template>

<style scoped>
.display-settings { border: 0; padding: 0; margin: 0; min-width: 0; }
legend { font-size: 18px; font-weight: 600; padding: 0; }
p, small { color: var(--color-text-secondary, #787b86); }
p { margin: 3px 0 16px; }
.options { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.option { display: flex; flex-direction: column; gap: 7px; padding: 12px; margin: 0; border: 1px solid #787b8645; border-radius: 10px; cursor: pointer; }
.option.selected { border-color: #5278ff; box-shadow: 0 0 0 1px #5278ff; }
.preview { display: flex; height: 68px; position: relative; overflow: hidden; border: 1px solid #787b8640; border-radius: 6px; background: #787b8610; }
.preview i:first-child { display: block; width: 62%; height: 100%; background: repeating-linear-gradient(to bottom, transparent 0 12px, #787b8630 12px 14px, transparent 14px 21px); }
.preview i:last-child { display: block; width: 38%; height: 100%; background: #787b8629; border-left: 1px solid #787b8655; }
.preview.overlay i:first-child { width: 100%; }
.preview.overlay i:last-child { position: absolute; right: 5%; top: 9%; height: 82%; border: 1px solid #787b8655; border-radius: 4px; background: color-mix(in srgb, var(--color-bg-primary, #fff) 85%, #787b86); box-shadow: -3px 2px 6px #0002; }
.option-title { display: flex; align-items: center; gap: 7px; font-weight: 600; }
input { margin: 0; accent-color: #5278ff; }
small { font-weight: 400; line-height: 1.5; }
@media (max-width: 520px) { .options { grid-template-columns: 1fr; } }
</style>

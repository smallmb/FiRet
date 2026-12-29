<script setup lang="ts">
import { Layers, PanelRight } from '@lucide/vue'
import { RadioGroupRoot, RadioGroupItem, RadioGroupIndicator, Label } from 'reka-ui'
import { copilotDisplayMode, type CopilotDisplayMode } from '../copilot/copilot-state'

const modes: { value: CopilotDisplayMode; title: string; description: string; icon: typeof PanelRight }[] = [
  { value: 'split', title: '侧边分栏', description: '助手与页面并排显示。', icon: PanelRight },
  { value: 'overlay', title: '浮层', description: '助手覆盖页面右侧。', icon: Layers },
]
</script>

<template>
  <div class="display-settings">
    <h3 id="display-mode-label">AI 助手展示方式</h3>
    <p>设置全站助手的打开方式。窄屏下助手会覆盖页面。</p>
    <RadioGroupRoot v-model="copilotDisplayMode" class="mode-list" aria-labelledby="display-mode-label">
      <div v-for="mode in modes" :key="mode.value" class="mode-row">
        <component :is="mode.icon" :size="20" class="mode-icon" aria-hidden="true" />
        <Label :for="'mode-' + mode.value" class="mode-label">
          <span>{{ mode.title }}</span><small>{{ mode.description }}</small>
        </Label>
        <RadioGroupItem :id="'mode-' + mode.value" :value="mode.value" class="mode-radio">
          <RadioGroupIndicator class="radio-indicator" />
        </RadioGroupItem>
      </div>
    </RadioGroupRoot>
  </div>
</template>

<style scoped>
/* 使用组件库单选控件，展示方式以紧凑列表呈现。 */
h3 { margin: 0; font-size: 18px; font-weight: 600; }
p, small { color: var(--color-text-secondary, #787b86); }
p { margin: 4px 0 16px; }
.mode-list { display: flex; flex-direction: column; }
.mode-row { display: flex; align-items: center; gap: 14px; padding: 14px 0; border-top: 1px solid var(--color-border, #787b8638); }
.mode-icon { color: var(--color-text-secondary, #787b86); flex-shrink: 0; }
.mode-label { display: flex; flex: 1; flex-direction: column; cursor: pointer; }
.mode-label span { font-weight: 500; }
small { font-size: 13px; }
.mode-radio { display: grid; place-items: center; width: 19px; height: 19px; padding: 0; border: 1px solid #787b8680; border-radius: 50%; background: transparent; cursor: pointer; }
.mode-radio[data-state=checked] { border-color: #5278ff; }
.radio-indicator { width: 9px; height: 9px; border-radius: 50%; background: #5278ff; }
.mode-radio:focus-visible { outline: 2px solid #5278ff; outline-offset: 3px; }
</style>

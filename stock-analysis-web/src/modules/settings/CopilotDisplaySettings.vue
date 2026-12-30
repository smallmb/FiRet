<script setup lang="ts">
import { computed } from 'vue'
import { Layers, PanelRight, RotateCcw } from '@lucide/vue'
import {
  Label,
  RadioGroupIndicator,
  RadioGroupItem,
  RadioGroupRoot,
  SliderRange,
  SliderRoot,
  SliderThumb,
  SliderTrack,
} from 'reka-ui'
import { COPILOT_SPLIT_DEFAULT } from '../copilot/copilot-split'
import {
  copilotDisplayMode,
  copilotSplitMaxWidth,
  copilotSplitWidth,
  saveCopilotSplitWidth,
  setCopilotSplitWidth,
  type CopilotDisplayMode,
} from '../copilot/copilot-state'

const SLIDER_MIN = 320
const SLIDER_MAX = 560

const modes: { value: CopilotDisplayMode; title: string; description: string; icon: typeof PanelRight }[] = [
  { value: 'split', title: '侧边分栏', description: '助手与页面并排显示，支持拖拽调整宽度。', icon: PanelRight },
  { value: 'overlay', title: '浮层', description: '助手以独立浮窗显示在页面上方，可自由拖拽位置。', icon: Layers },
]

const sliderWidth = computed(() => Math.min(SLIDER_MAX, Math.max(SLIDER_MIN, copilotSplitWidth.value)))
const previewSidebarRatio = computed(() => Math.round((sliderWidth.value / 1440) * 100))

function onWidthUpdate(values: number[] | undefined) {
  const next = values?.[0]
  if (typeof next === 'number' && Number.isFinite(next)) {
    setCopilotSplitWidth(next)
  }
}

function resetWidth() {
  setCopilotSplitWidth(COPILOT_SPLIT_DEFAULT)
  saveCopilotSplitWidth()
}
</script>

<template>
  <div class="display-settings">
    <div class="section-head">
      <div>
        <h3 id="display-mode-label">AI 助手工作区</h3>
        <p>设置全站 AI 助手的打开方式与分栏宽度。窄屏下助手会自动切换为覆盖展示。</p>
      </div>
    </div>

    <RadioGroupRoot v-model="copilotDisplayMode" class="mode-list" aria-labelledby="display-mode-label">
      <label
        v-for="mode in modes"
        :key="mode.value"
        :for="'mode-' + mode.value"
        class="mode-row"
        :class="{ active: copilotDisplayMode === mode.value }"
      >
        <span class="mode-icon-box" aria-hidden="true">
          <component :is="mode.icon" :size="19" />
        </span>
        <Label :for="'mode-' + mode.value" class="mode-label">
          <span>{{ mode.title }}</span>
          <small>{{ mode.description }}</small>
        </Label>
        <RadioGroupItem :id="'mode-' + mode.value" :value="mode.value" class="mode-radio">
          <RadioGroupIndicator class="radio-indicator" />
        </RadioGroupItem>
      </label>
    </RadioGroupRoot>

    <div class="width-section" :class="{ muted: copilotDisplayMode === 'overlay' }">
      <div class="width-head">
        <div>
          <span id="split-width-label" class="width-title">侧边分栏宽度</span>
          <small>可在 {{ SLIDER_MIN }}px – {{ SLIDER_MAX }}px 之间调节，或直接拖动分栏左边缘。</small>
        </div>
        <div class="width-badges">
          <span class="width-value" data-numeric>{{ sliderWidth }} px</span>
          <button
            v-if="sliderWidth !== COPILOT_SPLIT_DEFAULT"
            type="button"
            class="reset-inline"
            @click="resetWidth"
          >
            <RotateCcw :size="13" aria-hidden="true" />默认 {{ COPILOT_SPLIT_DEFAULT }}px
          </button>
        </div>
      </div>

      <SliderRoot
        class="width-slider"
        :model-value="[sliderWidth]"
        :min="SLIDER_MIN"
        :max="SLIDER_MAX"
        :step="10"
        aria-labelledby="split-width-label"
        @update:model-value="onWidthUpdate"
        @value-commit="saveCopilotSplitWidth"
      >
        <SliderTrack class="slider-track">
          <SliderRange class="slider-range" />
        </SliderTrack>
        <SliderThumb class="slider-thumb" aria-label="侧边分栏宽度" />
      </SliderRoot>

      <div class="slider-scale" data-numeric>
        <span>{{ SLIDER_MIN }}px 紧凑</span>
        <span>{{ COPILOT_SPLIT_DEFAULT }}px 默认</span>
        <span>{{ SLIDER_MAX }}px 宽屏</span>
      </div>

      <div class="layout-preview" aria-hidden="true">
        <div class="preview-main">
          <span>页面内容区</span>
        </div>
        <div class="preview-copilot" :style="{ width: previewSidebarRatio + '%' }">
          <span>AI {{ sliderWidth }}px</span>
        </div>
      </div>

      <p v-if="copilotDisplayMode === 'overlay'" class="width-note">
        当前为浮层模式，宽度偏好已保存，切换为侧边分栏时立即生效。
      </p>
      <p v-else-if="copilotSplitMaxWidth < sliderWidth" class="width-note">
        当前窗口较窄，实际分栏宽度会自动限制为 {{ copilotSplitWidth }} px 以保留主内容区空间。
      </p>
    </div>
  </div>
</template>

<style scoped>
/* 使用组件库单选与滑块控件，分栏宽度提供实时比例预览。 */
h3 { margin: 0; font-size: 18px; font-weight: 600; }
p, small { color: var(--color-text-secondary, #787b86); margin: 0; }
.section-head p { margin: 4px 0 16px; font-size: 13px; }
.mode-list { display: flex; flex-direction: column; gap: 10px; }
.mode-row {
  display: flex; align-items: center; gap: 14px; padding: 14px;
  border: 1px solid var(--color-border, #787b8638); border-radius: 11px;
  cursor: pointer; transition: border-color .15s ease, background-color .15s ease;
}
.mode-row:hover { background: color-mix(in srgb, var(--color-text-primary, #131722) 4%, transparent); }
.mode-row.active {
  border-color: #2962ff;
  background: color-mix(in srgb, #2962ff 8%, transparent);
}
.mode-icon-box {
  display: grid; place-items: center; width: 34px; height: 34px; border-radius: 8px; flex-shrink: 0;
  background: color-mix(in srgb, var(--color-text-primary, #131722) 7%, transparent);
  color: var(--color-text-secondary, #787b86);
}
.mode-row.active .mode-icon-box {
  background: color-mix(in srgb, #2962ff 18%, transparent);
  color: #5278ff;
}
.mode-label { display: flex; flex: 1; flex-direction: column; gap: 2px; cursor: pointer; }
.mode-label span { font-weight: 600; color: var(--color-text-primary, #131722); }
small { font-size: 12.5px; line-height: 1.45; }
.mode-radio { display: grid; place-items: center; width: 19px; height: 19px; padding: 0; border: 1px solid #787b8680; border-radius: 50%; background: transparent; cursor: pointer; flex-shrink: 0; }
.mode-radio[data-state=checked] { border-color: #2962ff; }
.radio-indicator { width: 9px; height: 9px; border-radius: 50%; background: #2962ff; }
.mode-radio:focus-visible, .slider-thumb:focus-visible { outline: 2px solid #5278ff; outline-offset: 3px; }

.width-section {
  margin-top: 20px; padding-top: 20px;
  border-top: 1px solid var(--color-border, #787b8630);
}
.width-section.muted .layout-preview { opacity: .6; }
.width-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
.width-title { display: block; font-weight: 600; font-size: 14px; color: var(--color-text-primary, #131722); margin-bottom: 2px; }
.width-badges { display: inline-flex; align-items: center; gap: 8px; }
.width-value {
  padding: 3px 10px; border-radius: 999px; font-size: 13px; font-weight: 600;
  color: #5278ff; background: color-mix(in srgb, #2962ff 14%, transparent);
}
.reset-inline {
  display: inline-flex; align-items: center; gap: 4px; padding: 4px 8px;
  border: 1px solid var(--color-border, #787b8645); border-radius: 7px;
  background: transparent; color: var(--color-text-secondary, #787b86);
  font: inherit; font-size: 12px; cursor: pointer;
}
.reset-inline:hover { color: var(--color-text-primary, #131722); }
.width-slider {
  position: relative; display: flex; align-items: center; user-select: none; touch-action: none;
  width: 100%; height: 22px; cursor: pointer;
}
.slider-track {
  position: relative; flex-grow: 1; height: 6px; border-radius: 999px;
  background: color-mix(in srgb, var(--color-text-primary, #131722) 12%, transparent);
}
.slider-range { position: absolute; height: 100%; border-radius: 999px; background: #2962ff; }
.slider-thumb {
  display: block; width: 18px; height: 18px; border-radius: 50%;
  background: #fff; border: 2px solid #2962ff; box-shadow: 0 2px 6px rgb(0 0 0 / 0.28);
  cursor: grab;
}
.slider-thumb:active { cursor: grabbing; }
.slider-scale {
  display: flex; justify-content: space-between; margin-top: 6px;
  font-size: 11.5px; color: var(--color-text-secondary, #787b86);
}
.layout-preview {
  display: flex; gap: 6px; margin-top: 14px; padding: 6px; height: 52px; box-sizing: border-box;
  border: 1px solid var(--color-border, #787b8638); border-radius: 10px;
  background: color-mix(in srgb, var(--color-text-primary, #131722) 3%, transparent);
}
.preview-main, .preview-copilot {
  display: grid; place-items: center; border-radius: 6px; font-size: 11.5px; font-weight: 500;
  white-space: nowrap; overflow: hidden;
}
.preview-main {
  flex: 1; min-width: 0; color: var(--color-text-secondary, #787b86);
  background: color-mix(in srgb, var(--color-text-primary, #131722) 6%, transparent);
}
.preview-copilot {
  flex-shrink: 0; min-width: 72px; color: #5278ff;
  border: 1px solid color-mix(in srgb, #2962ff 45%, transparent);
  background: color-mix(in srgb, #2962ff 14%, transparent);
  transition: width .12s ease-out;
}
.width-note { margin-top: 10px; font-size: 12px; }
</style>

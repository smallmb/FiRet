<script setup lang="ts">
import { computed, ref } from 'vue'
import { Monitor, Moon, RotateCcw, Sun } from '@lucide/vue'
import FlashNumber from '../../components/FlashNumber.vue'
import {
  Label,
  RadioGroupIndicator,
  RadioGroupItem,
  RadioGroupRoot,
  SwitchRoot,
  SwitchThumb,
} from 'reka-ui'
import {
  DEFAULT_PREFERENCES,
  PRICE_COLORS,
  defaultMarket,
  headerStyle,
  homeScene,
  preferences,
  priceColorScheme,
  quoteFlash,
  reducedMotion,
  resetPreferences,
  resolvedTheme,
  tabularNums,
  themeMode,
  uiDensity,
  type DefaultMarket,
  type HeaderStyle,
  type HomeScene,
  type PriceColorScheme,
  type ThemeMode,
  type UiDensity,
} from '../../platform/preferences'

const themeOptions: { value: ThemeMode; title: string; description: string; icon: typeof Moon }[] = [
  { value: 'dark', title: '深色', description: '纯黑背景，适合长时间盯盘', icon: Moon },
  { value: 'light', title: '浅色', description: '明亮清晰，适合日间阅读', icon: Sun },
  { value: 'system', title: '跟随系统', description: '自动同步操作系统外观', icon: Monitor },
]

const priceSchemeOptions: {
  value: PriceColorScheme
  title: string
  description: string
  upLabel: string
  downLabel: string
}[] = [
  {
    value: 'cn',
    title: '红涨绿跌',
    description: 'A 股与港股常用行情配色',
    upLabel: '涨 ' + PRICE_COLORS.cn.up,
    downLabel: '跌 ' + PRICE_COLORS.cn.down,
  },
  {
    value: 'intl',
    title: '绿涨红跌',
    description: '欧美及国际市场行情配色',
    upLabel: '涨 ' + PRICE_COLORS.intl.up,
    downLabel: '跌 ' + PRICE_COLORS.intl.down,
  },
]

const headerStyleOptions: { value: HeaderStyle; label: string }[] = [
  { value: 'solid', label: '实底磨砂' },
  { value: 'glass', label: '通透玻璃' },
]

const homeSceneOptions: { value: HomeScene; label: string }[] = [
  { value: 'sharks', label: '深海鲨鱼' },
  { value: 'nexus', label: '星云球体' },
]

const densityOptions: { value: UiDensity; label: string }[] = [
  { value: 'comfortable', label: '舒适' },
  { value: 'compact', label: '紧凑' },
]

const marketOptions: { value: DefaultMarket; label: string }[] = [
  { value: 'CN', label: 'A 股 (CN)' },
  { value: 'HKEX', label: '港股 (HKEX)' },
]

const isDefault = computed(() => {
  const current = preferences.value
  return (
    current.themeMode === DEFAULT_PREFERENCES.themeMode
    && current.priceColorScheme === DEFAULT_PREFERENCES.priceColorScheme
    && current.headerStyle === DEFAULT_PREFERENCES.headerStyle
    && current.tabularNums === DEFAULT_PREFERENCES.tabularNums
    && current.quoteFlash === DEFAULT_PREFERENCES.quoteFlash
    && current.reducedMotion === DEFAULT_PREFERENCES.reducedMotion
    && current.uiDensity === DEFAULT_PREFERENCES.uiDensity
    && current.defaultMarket === DEFAULT_PREFERENCES.defaultMarket
    && current.homeScene === DEFAULT_PREFERENCES.homeScene
  )
})

const demoPrice = ref(12821.85)
const demoPriceText = computed(() =>
  demoPrice.value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
)
function stepDemo(delta: number) {
  demoPrice.value = Math.round((demoPrice.value + delta) * 100) / 100
}
</script>

<template>
  <div class="appearance-stack">
    <div class="section-bar">
      <div>
        <h2>外观与界面</h2>
        <p>自定义主题、涨跌配色、导航栏质感与数据排版，修改即时生效并自动保存。</p>
      </div>
      <button type="button" class="reset-btn" :disabled="isDefault" @click="resetPreferences">
        <RotateCcw :size="14" aria-hidden="true" />
        恢复默认
      </button>
    </div>

    <section class="pref-card" aria-labelledby="pref-theme-heading">
      <div class="card-head">
        <div>
          <h3 id="pref-theme-heading">主题外观</h3>
          <p>支持深色、浅色或跟随操作系统自动切换。</p>
        </div>
        <span v-if="themeMode === 'system'" class="status-pill">
          当前生效：{{ resolvedTheme === 'dark' ? '深色' : '浅色' }}
        </span>
      </div>
      <RadioGroupRoot v-model="themeMode" class="card-grid three-col" aria-labelledby="pref-theme-heading">
        <label
          v-for="option in themeOptions"
          :key="option.value"
          :for="'pref-theme-' + option.value"
          class="choice-card"
          :class="{ active: themeMode === option.value }"
        >
          <div class="choice-top">
            <span class="choice-icon"><component :is="option.icon" :size="18" aria-hidden="true" /></span>
            <RadioGroupItem :id="'pref-theme-' + option.value" :value="option.value" class="radio-dot">
              <RadioGroupIndicator class="radio-indicator" />
            </RadioGroupItem>
          </div>
          <span class="choice-title">{{ option.title }}</span>
          <small class="choice-desc">{{ option.description }}</small>
        </label>
      </RadioGroupRoot>
    </section>

    <section class="pref-card" aria-labelledby="pref-price-heading">
      <div class="card-head">
        <div>
          <h3 id="pref-price-heading">涨跌配色方案</h3>
          <p>全站行情涨跌幅、指数卡片、K 线和迷你走势图同步生效。</p>
        </div>
        <div class="price-preview" aria-label="涨跌配色实时预览">
          <span class="preview-chip is-up" data-numeric>+3.42%</span>
          <span class="preview-chip is-down" data-numeric>-1.85%</span>
        </div>
      </div>
      <RadioGroupRoot v-model="priceColorScheme" class="card-grid two-col" aria-labelledby="pref-price-heading">
        <label
          v-for="option in priceSchemeOptions"
          :key="option.value"
          :for="'pref-scheme-' + option.value"
          class="choice-card"
          :class="{ active: priceColorScheme === option.value }"
        >
          <div class="choice-top">
            <div class="swatch-pair" aria-hidden="true">
              <span class="swatch" :style="{ background: PRICE_COLORS[option.value].up }" />
              <span class="swatch" :style="{ background: PRICE_COLORS[option.value].down }" />
            </div>
            <RadioGroupItem :id="'pref-scheme-' + option.value" :value="option.value" class="radio-dot">
              <RadioGroupIndicator class="radio-indicator" />
            </RadioGroupItem>
          </div>
          <span class="choice-title">{{ option.title }}</span>
          <small class="choice-desc">{{ option.description }}</small>
        </label>
      </RadioGroupRoot>
    </section>

    <section class="pref-card" aria-labelledby="pref-layout-heading">
      <div class="card-head">
        <div>
          <h3 id="pref-layout-heading">导航、排版与默认市场</h3>
          <p>控制顶部导航栏遮罩、等宽数字对齐、界面紧凑度和默认市场视角。</p>
        </div>
      </div>

      <div class="pref-rows">
        <div class="pref-row">
          <div class="row-copy">
            <span id="pref-home-scene-label" class="row-title">首页视觉场景</span>
            <small>可在深海鲨鱼字符背景与 3D 星云球体之间切换（首页底部亦可随时切换）。</small>
          </div>
          <RadioGroupRoot
            v-model="homeScene"
            class="segmented"
            aria-labelledby="pref-home-scene-label"
          >
            <RadioGroupItem
              v-for="option in homeSceneOptions"
              :key="option.value"
              :value="option.value"
              class="segment-item"
            >
              {{ option.label }}
            </RadioGroupItem>
          </RadioGroupRoot>
        </div>

        <div class="pref-row">
          <div class="row-copy">
            <span id="pref-header-style-label" class="row-title">顶部导航栏样式</span>
            <small>实底磨砂可防止页面滚动时标题穿透导航栏；首页始终保留沉浸式透明页头。</small>
          </div>
          <RadioGroupRoot
            v-model="headerStyle"
            class="segmented"
            aria-labelledby="pref-header-style-label"
          >
            <RadioGroupItem
              v-for="option in headerStyleOptions"
              :key="option.value"
              :value="option.value"
              class="segment-item"
            >
              {{ option.label }}
            </RadioGroupItem>
          </RadioGroupRoot>
        </div>

        <div class="pref-row">
          <div class="row-copy">
            <Label for="pref-tabular-nums" class="row-title">等宽数字排版</Label>
            <small>
              在表格、报价和指标中启用 <code>tabular-nums</code>，避免数字刷新时抖动。
              <span class="numeric-sample" data-numeric>1,234.56 · 8,888.88</span>
            </small>
          </div>
          <SwitchRoot
            id="pref-tabular-nums"
            v-model="tabularNums"
            class="pref-switch"
            aria-label="等宽数字排版"
          >
            <SwitchThumb class="pref-switch-thumb" />
          </SwitchRoot>
        </div>

        <div class="pref-row">
          <div class="row-copy">
            <Label for="pref-quote-flash" class="row-title">行情变动闪烁</Label>
            <small class="flash-demo-line">
              指数与个股报价更新时，仅对变化的尾数按涨跌色高亮闪烁并渐隐回落。
              <span class="flash-demo-pill" data-numeric>
                <FlashNumber :value="demoPrice" :text="demoPriceText" identity="demo-a50" />
                <button type="button" class="mini-tick" @click="stepDemo(0.14)">涨一跳</button>
                <button type="button" class="mini-tick" @click="stepDemo(-0.17)">跌一跳</button>
              </span>
            </small>
          </div>
          <SwitchRoot
            id="pref-quote-flash"
            v-model="quoteFlash"
            class="pref-switch"
            aria-label="行情变动闪烁"
          >
            <SwitchThumb class="pref-switch-thumb" />
          </SwitchRoot>
        </div>

        <div class="pref-row">
          <div class="row-copy">
            <span id="pref-density-label" class="row-title">界面密度</span>
            <small>紧凑模式缩小卡片内边距和表格行高，同屏展示更多数据。</small>
          </div>
          <RadioGroupRoot
            v-model="uiDensity"
            class="segmented"
            aria-labelledby="pref-density-label"
          >
            <RadioGroupItem
              v-for="option in densityOptions"
              :key="option.value"
              :value="option.value"
              class="segment-item"
            >
              {{ option.label }}
            </RadioGroupItem>
          </RadioGroupRoot>
        </div>

        <div class="pref-row">
          <div class="row-copy">
            <span id="pref-market-label" class="row-title">默认市场</span>
            <small>打开市场概览与选股视图时优先展示的市场范围。</small>
          </div>
          <RadioGroupRoot
            v-model="defaultMarket"
            class="segmented"
            aria-labelledby="pref-market-label"
          >
            <RadioGroupItem
              v-for="option in marketOptions"
              :key="option.value"
              :value="option.value"
              class="segment-item"
            >
              {{ option.label }}
            </RadioGroupItem>
          </RadioGroupRoot>
        </div>
      </div>
    </section>

    <section class="pref-card" aria-labelledby="pref-perf-heading">
      <div class="card-head">
        <div>
          <h3 id="pref-perf-heading">性能优化</h3>
          <p>在低功耗设备、远程桌面或长时间多标签盯盘时降低 CPU / GPU 占用。</p>
        </div>
      </div>

      <div class="pref-rows">
        <div class="pref-row">
          <div class="row-copy">
            <span id="pref-home-scene-label" class="row-title">首页视觉场景</span>
            <small>可在深海鲨鱼字符背景与 3D 星云球体之间切换（首页底部亦可随时切换）。</small>
          </div>
          <RadioGroupRoot
            v-model="homeScene"
            class="segmented"
            aria-labelledby="pref-home-scene-label"
          >
            <RadioGroupItem
              v-for="option in homeSceneOptions"
              :key="option.value"
              :value="option.value"
              class="segment-item"
            >
              {{ option.label }}
            </RadioGroupItem>
          </RadioGroupRoot>
        </div>

        <div class="pref-row">
          <div class="row-copy">
            <Label for="pref-reduced-motion" class="row-title">减少动画</Label>
            <small>
              统一关闭或暂停首页动态鲨鱼背景、行情数字闪烁、骨架屏扫光及页面过渡动效（默认关闭）。
            </small>
          </div>
          <SwitchRoot
            id="pref-reduced-motion"
            v-model="reducedMotion"
            class="pref-switch"
            aria-label="减少动画"
          >
            <SwitchThumb class="pref-switch-thumb" />
          </SwitchRoot>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.appearance-stack { display: flex; flex-direction: column; gap: 16px; }
.flash-demo-line { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.flash-demo-pill { display: inline-flex; align-items: center; gap: 6px; padding: 2px 8px; border-radius: 7px; border: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 12%, transparent); background: color-mix(in srgb, var(--color-text-primary, #131722) 4%, transparent); color: var(--color-text-primary, #131722); font-size: 13px; font-weight: 600; }
.mini-tick { padding: 1px 6px; border-radius: 5px; border: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 16%, transparent); background: transparent; color: var(--color-text-secondary, #787b86); font-size: 11px; font-weight: 500; cursor: pointer; }
.mini-tick:hover { color: var(--color-text-primary, #131722); border-color: color-mix(in srgb, var(--color-text-primary, #131722) 32%, transparent); }
.section-bar { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
h2 { margin: 0; font-size: 20px; line-height: 1.35; font-weight: 650; }
h3 { margin: 0; font-size: 16px; line-height: 1.4; font-weight: 600; }
p, small { margin: 0; color: var(--color-text-secondary, #787b86); }
.section-bar p { margin-top: 3px; font-size: 13px; }
.reset-btn {
  display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px;
  border: 1px solid var(--color-border, #787b8655); border-radius: 8px;
  background: transparent; color: inherit; font: inherit; font-size: 13px; cursor: pointer;
  transition: background-color .15s ease, border-color .15s ease;
}
.reset-btn:hover:enabled { background: color-mix(in srgb, var(--color-text-primary, #131722) 6%, transparent); }
.reset-btn:disabled { opacity: .45; cursor: not-allowed; }
.pref-card {
  border: 1px solid var(--color-border, #787b8638);
  border-radius: 14px;
  padding: 20px 22px;
  background: var(--color-bg-primary, #fff);
}
.card-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; flex-wrap: wrap; margin-bottom: 16px; }
.card-head p { margin-top: 2px; font-size: 13px; }
.status-pill {
  padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 500;
  background: color-mix(in srgb, #2962ff 12%, transparent);
  color: #5278ff;
  white-space: nowrap;
}
.price-preview { display: inline-flex; align-items: center; gap: 8px; flex-shrink: 0; }
.preview-chip {
  display: inline-flex; align-items: center; padding: 4px 10px; border-radius: 999px;
  font-size: 13px; font-weight: 600; letter-spacing: .01em;
}
.preview-chip.is-up {
  color: var(--color-up, #f23645);
  background: color-mix(in srgb, var(--color-up, #f23645) 14%, transparent);
}
.preview-chip.is-down {
  color: var(--color-down, #089981);
  background: color-mix(in srgb, var(--color-down, #089981) 14%, transparent);
}
.card-grid { display: grid; gap: 12px; }
.three-col { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.two-col { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.choice-card {
  display: flex; flex-direction: column; gap: 4px; padding: 14px;
  border: 1px solid var(--color-border, #787b8640); border-radius: 11px;
  background: transparent; cursor: pointer;
  transition: border-color .15s ease, background-color .15s ease;
}
.choice-card:hover { background: color-mix(in srgb, var(--color-text-primary, #131722) 4%, transparent); }
.choice-card.active {
  border-color: #2962ff;
  background: color-mix(in srgb, #2962ff 8%, transparent);
}
.choice-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }
.choice-icon {
  display: grid; place-items: center; width: 32px; height: 32px; border-radius: 8px;
  background: color-mix(in srgb, var(--color-text-primary, #131722) 7%, transparent);
  color: var(--color-text-primary, #131722);
}
.choice-card.active .choice-icon {
  background: color-mix(in srgb, #2962ff 18%, transparent);
  color: #5278ff;
}
.swatch-pair { display: inline-flex; align-items: center; gap: 6px; }
.swatch { width: 18px; height: 18px; border-radius: 50%; box-shadow: inset 0 0 0 1px rgb(0 0 0 / 0.14); }
.choice-title { font-weight: 600; font-size: 14px; color: var(--color-text-primary, #131722); }
.choice-desc { font-size: 12px; line-height: 1.45; }
.radio-dot {
  display: grid; place-items: center; width: 18px; height: 18px; padding: 0;
  border: 1px solid #787b8680; border-radius: 50%; background: transparent; cursor: pointer;
}
.radio-dot[data-state=checked] { border-color: #2962ff; }
.radio-indicator { width: 8px; height: 8px; border-radius: 50%; background: #2962ff; }
.radio-dot:focus-visible, .segment-item:focus-visible, .pref-switch:focus-visible {
  outline: 2px solid #5278ff; outline-offset: 2px;
}
.pref-rows { display: flex; flex-direction: column; }
.pref-row {
  display: flex; align-items: center; justify-content: space-between; gap: 18px;
  padding: 14px 0; border-top: 1px solid var(--color-border, #787b8630);
}
.pref-row:first-child { padding-top: 4px; border-top: 0; }
.pref-row:last-child { padding-bottom: 0; }
.row-copy { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.row-title { font-weight: 600; font-size: 14px; color: var(--color-text-primary, #131722); }
.row-copy small { font-size: 12.5px; line-height: 1.5; }
.row-copy code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 11.5px; padding: 1px 5px; border-radius: 4px;
  background: color-mix(in srgb, var(--color-text-primary, #131722) 8%, transparent);
}
.numeric-sample {
  display: inline-block; margin-left: 6px; padding: 1px 6px; border-radius: 5px;
  color: var(--color-text-primary, #131722);
  background: color-mix(in srgb, var(--color-text-primary, #131722) 7%, transparent);
}
.segmented {
  display: inline-flex; align-items: center; gap: 3px; padding: 3px; flex-shrink: 0;
  border: 1px solid var(--color-border, #787b8640); border-radius: 9px;
  background: color-mix(in srgb, var(--color-text-primary, #131722) 4%, transparent);
}
.segment-item {
  border: 0; border-radius: 6px; padding: 6px 12px;
  background: transparent; color: var(--color-text-secondary, #787b86);
  font: inherit; font-size: 13px; font-weight: 500; cursor: pointer; white-space: nowrap;
  transition: background-color .15s ease, color .15s ease;
}
.segment-item:hover { color: var(--color-text-primary, #131722); }
.segment-item[data-state=checked] {
  background: var(--color-bg-primary, #fff);
  color: var(--color-text-primary, #131722);
  box-shadow: 0 1px 3px rgb(0 0 0 / 0.16), 0 0 0 1px var(--color-border, #787b8630);
}
.pref-switch {
  display: flex; align-items: center; flex-shrink: 0; width: 42px; height: 24px; padding: 2px;
  border: 0; border-radius: 999px; background: #787b8670; cursor: pointer;
  transition: background-color .15s ease;
}
.pref-switch[data-state=checked] { background: #2962ff; }
.pref-switch-thumb {
  width: 20px; height: 20px; border-radius: 50%; background: #fff;
  transition: transform .15s ease;
}
.pref-switch-thumb[data-state=checked] { transform: translateX(18px); }
@media (max-width: 680px) {
  .three-col, .two-col { grid-template-columns: minmax(0, 1fr); }
  .pref-row { flex-direction: column; align-items: flex-start; gap: 10px; }
}
</style>

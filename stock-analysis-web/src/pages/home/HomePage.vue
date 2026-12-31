<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Orbit, Waves } from '@lucide/vue'
import { ToggleGroupItem, ToggleGroupRoot } from 'reka-ui'
import { homeScene, reducedMotion, resolvedTheme, type HomeScene } from '../../platform/preferences'
import NexusSphere from './NexusSphere.vue'

const sharkCanvas = ref<HTMLCanvasElement | null>(null)
const theme = computed<'dark' | 'light'>(() => resolvedTheme.value)
const reduced = computed<boolean>(() => reducedMotion.value)

let sharkOcean: {
  destroy(): void
  setTheme?(next: 'dark' | 'light'): void
  setReducedMotion?(enabled: boolean): void
} | undefined
let disposed = false

function destroySharks() {
  sharkOcean?.destroy()
  sharkOcean = undefined
}

async function mountSharks() {
  destroySharks()
  await nextTick()
  if (disposed || homeScene.value !== 'sharks' || !sharkCanvas.value) return
  try {
    // 从项目内加载鲨鱼动画模块，并挂接到背景画布，实时跟随纯白/纯黑主题与减少动画设置。
    const engineUrl = '/vendor/ascii-sharks/index.js'
    const sharkModule = await import(/* @vite-ignore */ engineUrl)
    if (!disposed && homeScene.value === 'sharks' && sharkCanvas.value) {
      sharkOcean = new sharkModule.OceanEngine(sharkCanvas.value)
      sharkOcean?.setTheme?.(theme.value)
      sharkOcean?.setReducedMotion?.(reduced.value)
    }
  } catch (error) {
    // 动画资源缺失时仍保留首页内容与公共导航。
    console.error('首页鲨鱼背景加载失败', error)
  }
}

function selectScene(value: unknown) {
  if (value === 'sharks' || value === 'nexus') {
    homeScene.value = value as HomeScene
  }
}

watch(theme, next => {
  sharkOcean?.setTheme?.(next)
})

watch(reduced, next => {
  sharkOcean?.setReducedMotion?.(next)
})

watch(homeScene, next => {
  if (next === 'sharks') {
    void mountSharks()
  } else {
    destroySharks()
  }
})

onMounted(() => {
  document.title = 'FiReT — 市场分析'
  if (homeScene.value === 'sharks') {
    void mountSharks()
  }
})

onBeforeUnmount(() => {
  disposed = true
  destroySharks()
})
</script>

<template>
  <main class="home-page" :class="`scene-${homeScene}`" :data-theme="theme">
    <section id="top" class="home-hero">
      <!-- 深海鲨鱼场景 -->
      <template v-if="homeScene === 'sharks'">
        <canvas ref="sharkCanvas" class="shark-ocean" aria-hidden="true"></canvas>
        <div class="shark-vignette" aria-hidden="true"></div>
      </template>

      <!-- 星云球体场景（支持拖拽旋转、悬停视差与节点直达） -->
      <NexusSphere v-else :theme="theme" :reduced-motion="reduced" />

      <div class="contentTrack-yE7yXmHu">
        <div class="contentMotion-yE7yXmHu">
          <div class="wrapper-mFgeM_ET">
            <div class="content-mFgeM_ET" :class="{ 'is-nexus-layout': homeScene === 'nexus' }">
              <h1 class="title-mFgeM_ET">让每一次市场分析更有依据</h1>
              <p class="info-mFgeM_ET">汇聚股票市场数据、技术指标与新闻情绪，构建更全面的市场认知。</p>
              <div class="cta-mFgeM_ET">
                <a class="ctaButton-mFgeM_ET slashButtonColor-UrcjOrs7 space-UrcjOrs7 slashButton-ElRns9Ai xlarge-ElRns9Ai" href="/markets/china/">
                  <span class="apply-overflow-tooltip apply-overflow-tooltip--allow-text apply-overflow-tooltip--check-children content-UrcjOrs7 content-ElRns9Ai" data-overflow-tooltip-text="探索市场">
                    <span class="children-ElRns9Ai onlyLabel-ElRns9Ai">探索市场</span>
                  </span>
                </a>
                <span class="ctaInfo-mFgeM_ET">
                  {{ homeScene === 'nexus' ? '拖拽旋转星云 · 点击节点直达业务视图' : '数据驱动 · 智能分析 · 趋势洞察' }}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 首页风格切换胶囊 -->
      <div class="scene-switcher-wrap">
        <ToggleGroupRoot
          type="single"
          :model-value="homeScene"
          aria-label="切换首页视觉场景"
          class="scene-switcher"
          @update:model-value="selectScene"
        >
          <ToggleGroupItem value="sharks" class="scene-switcher-btn">
            <Waves :size="14" aria-hidden="true" />
            <span>深海鲨鱼</span>
          </ToggleGroupItem>
          <ToggleGroupItem value="nexus" class="scene-switcher-btn">
            <Orbit :size="14" aria-hidden="true" />
            <span>星云球体</span>
          </ToggleGroupItem>
        </ToggleGroupRoot>
      </div>
    </section>
  </main>
</template>

<style scoped>
.home-page {
  min-height: 100svh;
  overflow: hidden;
  background: #000;
  color: #fff;
  color-scheme: dark;
  transition: background-color 180ms ease, color 180ms ease;
}

.home-hero {
  position: relative;
  display: flex;
  min-height: 100svh;
  overflow: hidden;
  isolation: isolate;
  background: #000;
  transition: background-color 180ms ease;
}

.shark-ocean {
  position: absolute;
  z-index: -1;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0.72;
  pointer-events: none;
  font-family: ui-monospace, "Cascadia Code", Consolas, monospace;
}

.shark-vignette {
  position: absolute;
  z-index: 0;
  inset: 0;
  pointer-events: none;
  background: radial-gradient(ellipse 40% 31% at 50% 18%, rgb(0 0 0 / 0.88) 0%, rgb(0 0 0 / 0.52) 58%, transparent 100%);
}

/* 首页排版直接随组件打包，避免从其他路由切回首页时因外链样式延迟加载在左上角闪字。 */
.contentTrack-yE7yXmHu,
.contentMotion-yE7yXmHu {
  position: relative;
  z-index: 2;
  display: flex;
  flex-direction: column;
  flex-grow: 1;
  width: 100%;
  pointer-events: none;
}

.wrapper-mFgeM_ET,
.content-mFgeM_ET {
  display: flex;
  flex-direction: column;
  align-items: center;
  flex-grow: 1;
  width: 100%;
}

.wrapper-mFgeM_ET {
  position: relative;
  justify-content: center;
}

.content-mFgeM_ET {
  box-sizing: border-box;
  justify-content: flex-start;
  margin-top: clamp(56px, 11vh, 148px);
  padding-top: var(--site-header-height, 64px);
  padding-inline: 20px;
}

/* 星云球体模式下将主标题轻轻上移，给中央 3D 球体与浮动节点留出开阔交互视野，并禁用拖拽误选文本。 */
.content-mFgeM_ET.is-nexus-layout {
  margin-top: clamp(20px, 4.5vh, 64px);
  user-select: none;
}

.title-mFgeM_ET {
  margin: 0;
  width: 100%;
  max-width: 1000px;
  color: #fff;
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
  font-size: clamp(32px, 4.4vw, 64px);
  line-height: 1.15;
  font-weight: 600;
  letter-spacing: -0.02em;
  text-align: center;
  text-wrap: balance;
}

.content-mFgeM_ET.is-nexus-layout .title-mFgeM_ET {
  font-size: clamp(28px, 3.4vw, 48px);
}

.info-mFgeM_ET {
  margin: 16px 0 0;
  width: 100%;
  max-width: 1000px;
  color: #b2b5be;
  font-size: clamp(16px, 1.5vw, 22px);
  line-height: 1.55;
  font-weight: 400;
  text-align: center;
}

.content-mFgeM_ET.is-nexus-layout .info-mFgeM_ET {
  margin-top: 10px;
  font-size: clamp(14px, 1.25vw, 17px);
}

.cta-mFgeM_ET {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  margin-top: 32px;
  width: 100%;
}

.content-mFgeM_ET.is-nexus-layout .cta-mFgeM_ET {
  margin-top: 20px;
  gap: 8px;
}

.ctaButton-mFgeM_ET {
  pointer-events: auto;
}

.ctaButton-mFgeM_ET,
.ctaButton-mFgeM_ET:hover,
.ctaButton-mFgeM_ET:focus,
.ctaButton-mFgeM_ET * {
  text-decoration: none !important;
}

.ctaInfo-mFgeM_ET {
  color: #fff;
  opacity: 0.55;
  font-size: 13px;
  line-height: 18px;
  text-align: center;
  text-shadow: 0 0 15px #000c;
}

/* 底部首页场景切换器 */
.scene-switcher-wrap {
  position: fixed;
  left: 50%;
  bottom: 24px;
  z-index: 20;
  transform: translateX(-50%);
}

.scene-switcher {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(18, 18, 20, 0.72);
  backdrop-filter: blur(14px);
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.32);
}

.scene-switcher-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 14px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: rgba(255, 255, 255, 0.68);
  font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 160ms ease, color 160ms ease;
}

.scene-switcher-btn:hover {
  color: #fff;
}

.scene-switcher-btn[data-state='on'] {
  background: rgba(255, 255, 255, 0.16);
  color: #fff;
  font-weight: 600;
}

/* 浅色主题下切换为纯白底 + 深墨前景 + 黑色主按钮，与全站亮色风格保持一致。 */
.home-page[data-theme="light"],
.home-page[data-theme="light"] .home-hero {
  background: #fff;
  color: #0f172a;
  color-scheme: light;
}

.home-page[data-theme="light"] .shark-ocean {
  opacity: 0.9;
}

.home-page[data-theme="light"] .shark-vignette {
  background: radial-gradient(ellipse 40% 31% at 50% 18%, rgb(255 255 255 / 0.92) 0%, rgb(255 255 255 / 0.56) 58%, transparent 100%);
}

.home-page[data-theme="light"] .title-mFgeM_ET {
  color: #0f172a !important;
}

.home-page[data-theme="light"] .info-mFgeM_ET {
  color: #475569 !important;
}

.home-page[data-theme="light"] .ctaButton-mFgeM_ET {
  background: transparent !important;
  color: #fff !important;
}

.home-page[data-theme="light"] .ctaButton-mFgeM_ET .content-UrcjOrs7,
.home-page[data-theme="light"] .ctaButton-mFgeM_ET .content-ElRns9Ai {
  background: transparent !important;
  color: #fff !important;
}

.home-page[data-theme="light"] .ctaButton-mFgeM_ET .content-UrcjOrs7::after {
  background: #0f172a !important;
}

.home-page[data-theme="light"] .ctaButton-mFgeM_ET:hover .content-UrcjOrs7::after {
  background: #1e293b !important;
}

.home-page[data-theme="light"] .ctaButton-mFgeM_ET .children-ElRns9Ai {
  color: #fff !important;
}

.home-page[data-theme="light"] .ctaInfo-mFgeM_ET {
  color: #64748b !important;
  opacity: 0.85;
  text-shadow: none;
}

.home-page[data-theme="light"] .scene-switcher {
  border-color: rgba(15, 23, 42, 0.12);
  background: rgba(255, 255, 255, 0.86);
  box-shadow: 0 8px 28px rgba(15, 23, 42, 0.1);
}

.home-page[data-theme="light"] .scene-switcher-btn {
  color: #64748b;
}

.home-page[data-theme="light"] .scene-switcher-btn:hover {
  color: #0f172a;
}

.home-page[data-theme="light"] .scene-switcher-btn[data-state='on'] {
  background: #0f172a;
  color: #fff;
}

@media (prefers-reduced-motion: reduce) {
  .home-page,
  .home-hero,
  .scene-switcher-btn {
    transition: none;
  }
}
</style>

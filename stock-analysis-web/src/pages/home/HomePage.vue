<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

const sharkCanvas = ref<HTMLCanvasElement | null>(null)
let sharkOcean: { destroy(): void } | undefined
let disposed = false

onMounted(async () => {
  document.title = 'FiReT — 市场分析'
  try {
    // 从项目内加载鲨鱼动画模块，并挂接到背景画布。
    const engineUrl = '/vendor/ascii-sharks/index.js'
    const sharkModule = await import(/* @vite-ignore */ engineUrl)
    if (!disposed && sharkCanvas.value) sharkOcean = new sharkModule.OceanEngine(sharkCanvas.value)
  } catch (error) {
    // 动画资源缺失时仍保留首页内容与公共导航。
    console.error('首页鲨鱼背景加载失败', error)
  }
})

onBeforeUnmount(() => {
  disposed = true
  sharkOcean?.destroy()
})
</script>

<template>
  <main class="home-page">
    <section id="top" class="home-hero">
      <!-- 动画仅作为背景层，鼠标交互交给前景页面。 -->
      <canvas ref="sharkCanvas" class="shark-ocean" aria-hidden="true"></canvas>
      <div class="contentTrack-yE7yXmHu">
        <div class="contentMotion-yE7yXmHu">
          <div class="wrapper-mFgeM_ET">
            <div class="content-mFgeM_ET">
              <h1 class="title-mFgeM_ET">让每一次市场分析更有依据</h1>
              <p class="info-mFgeM_ET">汇聚股票市场数据、技术指标与新闻情绪，构建更全面的市场认知。</p>
              <div class="cta-mFgeM_ET">
                <a class="ctaButton-mFgeM_ET slashButtonColor-UrcjOrs7 space-UrcjOrs7 slashButton-ElRns9Ai xlarge-ElRns9Ai" href="/markets/china/">
                  <span class="apply-overflow-tooltip apply-overflow-tooltip--allow-text apply-overflow-tooltip--check-children content-UrcjOrs7 content-ElRns9Ai" data-overflow-tooltip-text="探索市场">
                    <span class="children-ElRns9Ai onlyLabel-ElRns9Ai">探索市场</span>
                  </span>
                </a>
                <span class="ctaInfo-mFgeM_ET">数据驱动 · 智能分析 · 趋势洞察</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  </main>
</template>

<style scoped>
.home-page {
  min-height: 100svh;
  overflow: hidden;
  background: var(--color-black, #000);
  color: var(--color-white, #fff);
  color-scheme: dark;
}

.home-hero {
  position: relative;
  display: flex;
  min-height: 100svh;
  overflow: hidden;
  isolation: isolate;
  background: var(--color-black, #000);
}

.shark-ocean {
  position: absolute;
  z-index: -1;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0.72;
  mask-image: radial-gradient(ellipse 40% 31% at 50% 18%, transparent 0%, rgb(0 0 0 / 40%) 58%, #000 100%);
  pointer-events: none;
  font-family: ui-monospace, "Cascadia Code", Consolas, monospace;
}
</style>

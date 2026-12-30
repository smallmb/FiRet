<script setup lang="ts">
import { computed, defineAsyncComponent, inject, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SiteHeader from './layout/SiteHeader.vue'
import GlobalPointer from './components/ui/GlobalPointer.vue'
import stylesheets from './layout/common-styles.json'
import { useSiteChrome } from './layout/use-site-chrome'
import { normalizePageLink } from './pages/page-address'
import { applyPreferencesToDocument, headerStyle, initPreferences } from './platform/preferences'
import { applyColorTheme, colorTheme, syncStoredTheme } from './platform/theme'
import { activeChartContext, activeDetailInstrument, copilotOpen, copilotOverlay, copilotFloatingStyle, copilotResizing, copilotSplitWidth, toggleCopilotDisplay, updateCopilotViewport, type CopilotContext } from './modules/copilot/copilot-state'
import { detailIdentity } from './modules/instruments/detail/identity'

// 首次渲染前即应用全局外观偏好，避免首屏主题或配色闪动。
initPreferences()

// 用户打开侧栏时再加载聊天运行时。
const ChartCopilotPanel = defineAsyncComponent(() => import('./modules/charts/native/ChartCopilotPanel.vue'))

const route = useRoute()
const router = useRouter()
const knownRoutes = inject<Set<string>>('replica-routes', new Set())
const header = ref<HTMLElement | null>(null)
const navigating = ref(false)
const error = ref('')
const copilotMounted = ref(false)
const solidHeader = computed(() => headerStyle.value === 'solid' && route.path !== '/')
const copilotContext = computed<CopilotContext>(() => {
  if (activeChartContext.value) return activeChartContext.value
  const detail = route.params.symbol ? detailIdentity(String(route.params.symbol), route.query) : null
  const instrument = activeDetailInstrument.value
  return { path: route.path, ...(detail && instrument?.symbol === detail.symbol
    ? { instrumentName: instrument.name, instrumentKind: instrument.kind }
    : detail && (detail.kind === 'stock' || detail.kind === 'index') ? { instrumentKind: detail.kind } : {}) }
})
watch(copilotOpen, open => { if (open) copilotMounted.value = true }, { immediate: true })
let observer: ResizeObserver | undefined
let headerFrame = 0
let contentScroll = 0

// 滚动只更新导航的两个样式变量，每帧最多写入一次，避免触发 Vue 页面重渲染。
function updateHeaderGlass(): void {
  headerFrame = 0
  if (!header.value) return
  if (solidHeader.value) {
    header.value.style.setProperty('--header-opacity', '0.94')
    header.value.style.setProperty('--header-blur', '18px')
    return
  }
  const progress = Math.min(1, Math.max(0, window.scrollY, contentScroll) / 80)
  const blend = progress * progress * (3 - 2 * progress)
  const baseOpacity = route.path === '/' ? 0.08 : 0.24
  const maxOpacity = 0.86
  header.value.style.setProperty('--header-opacity', (baseOpacity + blend * (maxOpacity - baseOpacity)).toFixed(3))
  header.value.style.setProperty('--header-blur', `${(blend * 24).toFixed(1)}px`)
}
function scheduleHeaderGlass(): void {
  if (header.value && !headerFrame) headerFrame = window.requestAnimationFrame(updateHeaderGlass)
}
// 阅读器和工作台可以独立滚动，统一使用当前内容区的滚动量驱动玻璃导航。
function updateContentScroll(event: Event): void {
  const top = (event as CustomEvent<{ top: number }>).detail?.top
  contentScroll = typeof top === 'number' && Number.isFinite(top) ? Math.max(0, top) : 0
  scheduleHeaderGlass()
}

// 全局导航只初始化一次，业务路由不再负责页头的样式、主题和监听。
useSiteChrome(message => { error.value = message }, () => document.addEventListener('click', navigate))
function navigate(event: MouseEvent): void {
  const anchor = (event.target as Element | null)?.closest<HTMLAnchorElement>('a[href]')
  if (!anchor || event.defaultPrevented || event.button !== 0 || anchor.target === '_blank' || anchor.hasAttribute('download')
    || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
  const address = anchor.getAttribute('href') || ''
  if (address === '#') { event.preventDefault(); return }
  if (address.startsWith('#')) return
  const url = new URL(anchor.href, location.origin)
  if (url.origin !== location.origin) return
  const normalized = normalizePageLink(url)
  const destination = `${normalized.pathname}${normalized.search}${normalized.hash}`
  if (router.resolve(destination).name === 'native-page' && !knownRoutes.has(normalized.pathname)
    && !knownRoutes.has(normalized.pathname.replace(/\/?$/, '/')) && !normalized.pathname.startsWith('/symbols/')) return
  event.preventDefault()
  void router.push(destination)
}

const removeBefore = router.beforeEach(() => { navigating.value = true; error.value = '' })
const removeAfter = router.afterEach(() => { navigating.value = false })
const removeError = router.onError(() => { navigating.value = false; error.value = '页面暂时无法加载，请刷新重试' })
// 默认纯黑深色主题，所有路由跟随用户选择，不再为单个页面锁定主题。
function syncTheme(): void {
  applyColorTheme(colorTheme.value, false)
}
watch(() => route.fullPath, () => {
  document.documentElement.classList.toggle('news-theme', route.path.startsWith('/news'))
  syncTheme()
  contentScroll = 0
  scheduleHeaderGlass()
  window.dispatchEvent(new Event('firet:dismiss-transient-overlays'))
  document.querySelectorAll<HTMLDialogElement>('dialog.replica-dialog[open]').forEach(dialog => dialog.close())
}, { immediate: true })
watch([solidHeader, headerStyle], () => updateHeaderGlass())

onMounted(() => {
  window.addEventListener('resize', updateCopilotViewport)
  const root = document.documentElement
  root.classList.add('app-shell-document', 'is-not-authenticated', 'is-not-pro')
  // 首次绘制即恢复现有偏好与主题，公共脚本尚未加载时也不短暂切成浅色。
  applyPreferencesToDocument()
  observer = new ResizeObserver(() => {
    root.style.setProperty('--site-header-height', `${header.value?.getBoundingClientRect().height || 64}px`)
  })
  if (header.value) observer.observe(header.value)
  updateHeaderGlass()
  window.addEventListener('scroll', scheduleHeaderGlass, { passive: true })
  window.addEventListener('firet:page-scroll', updateContentScroll)
  window.addEventListener('storage', syncStoredTheme)
})
onBeforeUnmount(() => {
  window.removeEventListener('resize', updateCopilotViewport)
  observer?.disconnect()
  window.removeEventListener('scroll', scheduleHeaderGlass)
  window.removeEventListener('firet:page-scroll', updateContentScroll)
  window.removeEventListener('storage', syncStoredTheme)
  if (headerFrame) window.cancelAnimationFrame(headerFrame)
  document.removeEventListener('click', navigate)
  removeBefore(); removeAfter(); removeError()
})
</script>

<template>
  <link v-for="href in stylesheets" :key="href" rel="stylesheet" :href="href" />
  <link v-if="route.path === '/'" rel="stylesheet" href="/assets/5c2891a14941f40e-28205.79739589c2a5f5bd4bf4.css" />
  <div class="app-shell" :class="{ 'copilot-resizing': copilotResizing }"
    :style="{ '--copilot-split-width': copilotSplitWidth + 'px' }">
    <!-- 全站复用原有公共导航，首页也使用同一套字体与控件。 -->
    <header ref="header" class="site-header-container"
      :class="{ 'header-solid': solidHeader, 'copilot-split': copilotOpen && !copilotOverlay, 'chart-split': activeChartContext }"><SiteHeader /></header>
    <div v-if="navigating" class="route-loading" role="status" aria-label="正在加载页面"></div>
    <p v-if="error" class="shell-error" role="alert">{{ error }}</p>
    <div class="route-content" :class="{ 'copilot-split': copilotOpen && !copilotOverlay && !activeChartContext }"
      :data-route-path="route.fullPath"><RouterView /></div>
    <!-- 图表提供分栏位置，其余页面使用固定侧栏，聊天运行时全站共用。 -->
    <Transition name="copilot-fade">
      <div id="global-copilot-slot" v-show="copilotOpen && !activeChartContext" class="global-copilot-slot"
        :class="{ 'is-overlay': copilotOverlay }" :style="copilotOverlay ? copilotFloatingStyle : undefined" />
    </Transition>
    <Teleport v-if="copilotMounted" :to="activeChartContext ? '#chart-copilot-slot' : '#global-copilot-slot'" defer>
      <ChartCopilotPanel :context="copilotContext" :overlay="copilotOverlay"
        @close="copilotOpen = false" @toggle-overlay="toggleCopilotDisplay" />
    </Teleport>
  </div>
  <GlobalPointer />
</template>

<style>
.app-shell { --copilot-split-width: 360px; }
/* 分栏外壳裁剪固定宽度的助手，展开时页面与面板同步变化。 */
.global-copilot-slot { position: fixed; top: var(--site-header-height, 64px); right: 0; bottom: 0; width: var(--copilot-split-width); z-index: 1001; overflow: hidden; border-radius: 16px; }
.global-copilot-slot.is-overlay {
  width: min(420px, 100vw);
  background: var(--color-bg-primary, #fff);
  border: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 14%, transparent);
  box-shadow: 0 18px 48px rgb(0 0 0 / 0.2), 0 4px 14px rgb(0 0 0 / 0.1);
}
.theme-dark .global-copilot-slot.is-overlay {
  background: #0d1017;
  border-color: rgb(255 255 255 / 0.16);
  box-shadow: 0 22px 56px rgb(0 0 0 / 0.72), 0 0 0 1px rgb(255 255 255 / 0.06);
}
.global-copilot-slot.is-overlay .copilot { border-left: 0; }
.global-copilot-slot:not(.is-overlay) .copilot, .copilot-panel:not(.overlay) .copilot { width: var(--copilot-split-width); }
.copilot-panel { overflow: hidden; border-radius: 16px; }
/* 桌面分栏延伸到窗口顶部，与页头工具栏处于同一高度。 */
@media (min-width: 801px) {
  .global-copilot-slot:not(.is-overlay) { top: 0; }
  /* 图表工作区从图表工具栏下方开始，分栏同时覆盖其上方的留白。 */
  .copilot-panel:not(.overlay) { position: relative; z-index: 1001; margin-top: calc(0px - var(--site-header-height, 64px) - 48px); }
  .global-copilot-slot:not(.is-overlay) .copilot-header,
  .copilot-panel:not(.overlay) .copilot-header { height: var(--site-header-height, 64px); }
  .global-copilot-slot:not(.is-overlay) .copilot,
  .copilot-panel:not(.overlay) .copilot { --copilot-toolbar-height: var(--site-header-height, 64px); }
}
.route-content { --copilot-content-inset: 0px; margin-right: 0; transition: margin-right .22s ease-out; }
.route-content.copilot-split { --copilot-content-inset: var(--copilot-split-width); margin-right: var(--copilot-split-width); }
.copilot-fade-enter-active, .copilot-fade-leave-active { transition: width .22s ease-out, opacity .18s ease; }
.copilot-fade-enter-from:not(.is-overlay):not(.overlay), .copilot-fade-leave-to:not(.is-overlay):not(.overlay) { width: 0; }
.copilot-fade-enter-from, .copilot-fade-leave-to { opacity: 0; }
@media (max-width: 800px) {
  .global-copilot-slot, .global-copilot-slot.is-overlay { width: min(420px, 100vw); }
  .global-copilot-slot:not(.is-overlay) .copilot, .copilot-panel:not(.overlay) .copilot { width: 100%; }
  .global-copilot-slot { box-shadow: -8px 0 24px #0003; }
  .copilot-fade-enter-from:not(.is-overlay):not(.overlay), .copilot-fade-leave-to:not(.is-overlay):not(.overlay) { width: 0; }
  .route-content.copilot-split { --copilot-content-inset: 0px; margin-right: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .copilot-fade-enter-active, .copilot-fade-leave-active, .route-content { transition: none; }
}
/* 页头常驻，原生路由只替换页头下方的业务内容。 */
.app-shell-document, .app-shell-document body, .app-shell-document #app { height: auto; min-height: 100%; overflow: visible; }
.app-shell { min-height: 100vh; background: var(--color-bg-primary, #fff); color: var(--color-text-primary, #131722); }
/* 页面、表格和导航共用背景变量，切换主题时同步更新。 */
.theme-dark { --color-bg-primary: #000 !important; --color-background-primary-neutral: #000; --color-background-primary-neutral-dark: #000; --no-background: #000; }
.theme-light { --color-bg-primary: #fff !important; --color-background-primary-neutral: #fff; --no-background: #fff; }
.app-shell-document body { background: var(--color-bg-primary, #000); }
/* 导航脱离文档流，首页保留透明视觉；业务页默认实底磨砂，避免正文穿透。 */
.site-header-container { --header-opacity: .08; --header-blur: 0px; --header-rgb: 255 255 255; position: fixed; inset: 0 0 auto; z-index: 1000; container-type: inline-size; container-name: site-header; background: transparent !important; pointer-events: none; }
.site-header-container { transition: right .22s ease-out, border-color .18s ease; }
.copilot-resizing .site-header-container, .copilot-resizing .route-content { transition: none; }
.site-header-container.copilot-split { right: var(--copilot-split-width); }
@media (min-width: 801px) {
  .site-header-container.copilot-split.chart-split { right: calc(var(--copilot-split-width) + 42px); }
}
@media (max-width: 800px) {
  .site-header-container.copilot-split { right: 0; }
}
@media (prefers-reduced-motion: reduce) {
  .site-header-container { transition: none; }
}
.theme-dark .site-header-container { --header-rgb: 0 0 0; }
/* 通透模式采样页面后方像素，覆盖完整页头高度后在底部轻微羽化。 */
.site-header-container::before, .site-header-container::after { content: ''; position: absolute; inset: 0 0 -12px; pointer-events: none; }
.site-header-container::before { z-index: 0; -webkit-backdrop-filter: blur(var(--header-blur)) saturate(1.15); backdrop-filter: blur(var(--header-blur)) saturate(1.15); -webkit-mask-image: linear-gradient(to bottom, #000 0%, #000 82%, transparent 100%); mask-image: linear-gradient(to bottom, #000 0%, #000 82%, transparent 100%); }
.site-header-container::after { z-index: 1; background: linear-gradient(to bottom, rgb(var(--header-rgb) / var(--header-opacity)) 0%, rgb(var(--header-rgb) / var(--header-opacity)) 82%, rgb(var(--header-rgb) / 0) 100%); }
/* 实底磨砂模式：非首页固定高不透明磨砂条和细分隔线，滚动标题永不穿透或重叠导航。 */
.site-header-container.header-solid {
  --header-opacity: 0.94;
  --header-blur: 18px;
  pointer-events: auto;
  border-bottom: 1px solid color-mix(in srgb, var(--color-text-primary, #131722) 10%, transparent);
}
.site-header-container.header-solid::before {
  inset: 0;
  -webkit-backdrop-filter: blur(var(--header-blur)) saturate(1.2);
  backdrop-filter: blur(var(--header-blur)) saturate(1.2);
  -webkit-mask-image: none;
  mask-image: none;
}
.site-header-container.header-solid::after {
  inset: 0;
  background: rgb(var(--header-rgb) / var(--header-opacity));
}
.site-header-container .tv-header { position: relative; top: auto; z-index: 2; pointer-events: auto; background: transparent !important; }
/* 原导航的内层也有实色背景，必须一起清除，才能统一由外壳控制玻璃与实底质感。 */
.site-header-container .tv-header__inner { background: transparent !important; }
@supports not ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) { .site-header-container { --header-opacity: .96 !important; } }
.site-header-container a, .site-header-container a:hover, .site-header-container a:focus-visible, [data-replica-menu] a { text-decoration: none !important; }
/* 新闻统一使用纯黑底，覆盖页面和页脚继承的灰色背景变量。 */
.theme-dark.news-theme { --color-text-primary: #ddd !important; --color-text-secondary: #969696 !important; --no-text: #ddd; background: #000; color-scheme: dark; }
.news-theme body, .news-theme .app-shell, .news-theme .route-content, .news-theme #tv-content, .news-theme #news-overview-page, .news-theme .tv-footer { background-color: var(--color-bg-primary) !important; }
.theme-dark.news-theme .site-header-container a { color: #ddd; }
.news-theme .site-header-container .tv-header__main-menu-item--highlighted > a { color: #2962ff; }
.route-content { min-height: 100dvh; }
.route-loading { position: fixed; top: var(--site-header-height, 64px); left: 0; right: 0; height: 2px; z-index: 1001; background: #2962ff; animation: route-pulse 1s ease-in-out infinite; }
@keyframes route-pulse { 50% { opacity: .35; } }
@media(prefers-reduced-motion:reduce) { .route-loading { animation: none; } }
.shell-error { position: fixed; top: calc(var(--site-header-height, 64px) + 12px); inset-inline: 16px; z-index: 1002; margin: 0; padding: 12px 24px; background: var(--color-bg-primary, #fff); color: #f23645; }
</style>

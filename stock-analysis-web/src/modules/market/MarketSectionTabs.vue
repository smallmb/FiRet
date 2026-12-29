<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
const props = defineProps<{ sections: { id: string; title: string; element: HTMLElement | null }[] }>()
const active = ref(''), scrolled = ref(false)
const buttons: HTMLButtonElement[] = []
let frame = 0, destination: string | null = null
const offset = () => (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--site-header-height')) || 64) + 93
// 常驻胶囊停靠线：与 TradingView 一致，位于页头下方 8 像素。
const stickyTop = () => (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--site-header-height')) || 64) + 8
const target = (element: HTMLElement) => Math.min(Math.max(0, document.documentElement.scrollHeight - innerHeight), Math.max(0, element.getBoundingClientRect().top + scrollY - offset()))
function update() {
  frame = 0
  // 参考 TradingView：首个分区完全滚过停靠线后才显示常驻胶囊，回到首屏时收起。
  const first = props.sections.find(item => item.element)
  scrolled.value = first ? first.element!.getBoundingClientRect().bottom <= stickyTop() : scrollY > 180
  const selected = props.sections.find(item => item.id === destination)
  if (selected?.element && Math.abs(scrollY - target(selected.element)) < 2) destination = null
  if (destination) { active.value = destination; return }
  const passed = props.sections.filter(item => item.element && item.element.getBoundingClientRect().top <= offset() + 30)
  active.value = scrollY > 0 && scrollY + innerHeight >= document.documentElement.scrollHeight - 2
    ? props.sections.at(-1)?.id || '' : passed.at(-1)?.id || props.sections[0]?.id || ''
}
// 只横向移动胶囊容器，避免 scrollIntoView 连带改变页面纵向滚动。
watch(active,id=>{const index=props.sections.findIndex(row=>row.id===id),button=buttons[index],parent=button?.parentElement;if(!button||!parent)return;const left=button.offsetLeft,right=left+button.offsetWidth;if(left<parent.scrollLeft||right>parent.scrollLeft+parent.clientWidth)parent.scrollTo({left:Math.max(0,left-(parent.clientWidth-button.offsetWidth)/2),behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})})
function schedule() { if (!frame) frame = requestAnimationFrame(update) }
function jump(index: number, focus = false) {
  const section = props.sections[index]
  if (!section?.element) return
  destination = active.value = section.id
  window.scrollTo({ top: target(section.element), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
  if (focus) buttons[index]?.focus({ preventScroll: true })
}
function key(event: KeyboardEvent, index: number) {
  const count = props.sections.length
  const next = event.key === 'Home' ? 0 : event.key === 'End' ? count - 1 : event.key === 'ArrowRight' ? (index + 1) % count : event.key === 'ArrowLeft' ? (index + count - 1) % count : -1
  if (next < 0) return
  event.preventDefault(); jump(next, true)
}
function cancel() { destination = null; schedule() }
// 仅操作当前组件持有的节点，滚动计算合并到动画帧，离页释放监听。
onMounted(() => {
  update(); window.addEventListener('scroll', schedule, { passive: true }); window.addEventListener('resize', schedule)
  window.addEventListener('wheel', cancel, { passive: true }); window.addEventListener('touchstart', cancel, { passive: true })
})
onBeforeUnmount(() => { if (frame) cancelAnimationFrame(frame); window.removeEventListener('scroll', schedule); window.removeEventListener('resize', schedule); window.removeEventListener('wheel', cancel); window.removeEventListener('touchstart', cancel) })
</script>
<template>
  <nav class="container-sticky-ICFJVRVE show-ICFJVRVE native-section-navigation" :class="{ scrolled }" aria-label="指数分区">
    <div class="navigation-ICFJVRVE" role="tablist"><button v-for="(section, index) in sections" :key="section.id" :ref="el => { if (el) buttons[index] = el as HTMLButtonElement }" type="button" role="tab" :data-section-tab="section.id" :aria-controls="section.id" :aria-selected="(active || sections[0]?.id) === section.id" :tabindex="(active || sections[0]?.id) === section.id ? 0 : -1" @click="jump(index)" @keydown="key($event, index)">{{ section.title }}</button></div>
  </nav>
</template>
<style scoped>
/* 分区胶囊对齐 TradingView：半透明圆角容器、浅色选中项、悬停描边和滚动后滑入的常驻状态。 */
.native-section-navigation{--section-capsule-bg:rgba(255,255,255,.6);--section-capsule-border:#ebebeb;--section-tab-color:#000;--section-tab-hover-color:#000;--section-tab-hover-border:#ebebeb;--section-tab-selected-bg:#222;--section-tab-selected-border:#000;--section-tab-selected-color:#fff;position:fixed;top:calc(var(--site-header-height,64px) + 8px);inset-inline:0;z-index:100;display:flex;justify-content:center;box-sizing:border-box;margin:0;padding:0 20px;opacity:0;visibility:hidden;transform:translateY(-72px);pointer-events:none;transition:transform .5s ease-in-out,opacity .5s ease-in-out,visibility linear .5s}
.native-section-navigation.scrolled{opacity:1;visibility:visible;transform:none;transition:transform .5s ease-in-out,opacity .5s ease-in-out,visibility}
:root[data-theme=dark] .native-section-navigation{--section-capsule-bg:rgba(0,0,0,.6);--section-capsule-border:#303030;--section-tab-color:#b8b8b8;--section-tab-hover-color:#fff;--section-tab-hover-border:#303030;--section-tab-selected-bg:#f2f2f2;--section-tab-selected-border:#dbdbdb;--section-tab-selected-color:#000}
@media(min-width:1024px){.native-section-navigation{padding-inline:32px}}
@media(min-width:1440px){.native-section-navigation{padding-inline:40px}}
@media(min-width:1920px){.native-section-navigation{padding-inline:100px}}
.navigation-ICFJVRVE{display:flex;gap:4px;box-sizing:border-box;width:fit-content;max-width:100%;padding:5px;border:1px solid var(--section-capsule-border);border-radius:36px;background:var(--section-capsule-bg);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);overflow-x:auto;overflow-y:hidden;scrollbar-width:none;pointer-events:auto}
/* 与 TradingView 一致：宽屏下胶囊四边内边距加大到 11px，文字使用抗锯齿渲染。 */
@media(min-width:1280px){.navigation-ICFJVRVE{padding:11px}}
.navigation-ICFJVRVE::-webkit-scrollbar{display:none}
.native-section-navigation .navigation-ICFJVRVE button[role="tab"]{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;box-sizing:border-box;height:28px;padding:0 11px;border:1px solid transparent;border-radius:14px;background:transparent;color:var(--section-tab-color);font:400 14px/18px -apple-system,BlinkMacSystemFont,"Trebuchet MS",Roboto,Ubuntu,sans-serif;font-feature-settings:"tnum","lnum";-webkit-font-smoothing:antialiased;white-space:nowrap;cursor:pointer;transition:color .12s,background-color .12s,border-color .12s}
.native-section-navigation .navigation-ICFJVRVE button[role="tab"]:hover{background-color:transparent !important;color:var(--section-tab-hover-color) !important;border-color:var(--section-tab-hover-border) !important}
.native-section-navigation .navigation-ICFJVRVE button[role="tab"][aria-selected="true"],.native-section-navigation .navigation-ICFJVRVE button[role="tab"][aria-selected="true"]:hover{background-color:var(--section-tab-selected-bg) !important;color:var(--section-tab-selected-color) !important;border-color:var(--section-tab-selected-border) !important}
.native-section-navigation .navigation-ICFJVRVE button:focus-visible{outline:2px solid #2962ff;outline-offset:-2px}
@media(prefers-reduced-motion:reduce){.native-section-navigation,.native-section-navigation.scrolled,.native-section-navigation .navigation-ICFJVRVE button[role="tab"]{transition:none}}
</style>

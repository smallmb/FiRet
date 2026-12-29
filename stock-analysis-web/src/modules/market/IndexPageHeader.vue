<script setup lang="ts">
import { nextTick, ref } from 'vue'
defineProps<{ mode: 'overview' | 'quotes'; regionLabel?: string; quotePath: string }>()
const open = ref(false), trigger = ref<HTMLButtonElement>(), menu = ref<HTMLElement>()
function outside(event: FocusEvent) { if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null)) open.value = false }
async function keyboard(event: KeyboardEvent) {
  if (event.key === 'Escape') { open.value = false; trigger.value?.focus(); return }
  if (event.key !== 'ArrowDown') return
  event.preventDefault(); open.value = true
  await nextTick(); (menu.value?.children[0] as HTMLElement | undefined)?.focus()
}
</script>
<template>
  <header class="index-page-header">
    <nav class="iph-breadcrumbs" aria-label="面包屑导航"><RouterLink to="/markets/china/">市场</RouterLink><span>/</span><RouterLink to="/markets/indices/" :aria-current="mode === 'overview' ? 'page' : undefined">市场指数</RouterLink><template v-if="regionLabel"><span>/</span><span aria-current="page">{{ regionLabel }}</span></template></nav>
    <div class="iph-hero"><p>市场指数</p><div class="iph-menu-wrap" @focusout="outside" @keydown="keyboard"><component :is="mode === 'overview' ? 'h1' : 'h2'" class="iph-mode-title"><button ref="trigger" type="button" aria-haspopup="menu" :aria-expanded="open" aria-controls="index-mode-menu" @click="open = !open">{{ mode === 'quotes' ? '行情' : '概览' }}<svg viewBox="0 0 28 28" width="28" height="28" aria-hidden="true"><path d="m.271 11.698 4.458-5.396L14 13.96l9.271-7.658 4.458 5.396L14 23.04.271 11.698Z" fill="currentColor"/></svg></button></component><nav v-if="open" id="index-mode-menu" ref="menu" class="iph-menu" aria-label="指数页面"><RouterLink to="/markets/indices/" :aria-current="mode === 'overview' ? 'page' : undefined" @click="open = false">概览</RouterLink><RouterLink :to="quotePath" :aria-current="mode === 'quotes' ? 'page' : undefined" @click="open = false">行情</RouterLink></nav></div></div>
  </header>
</template>
<style scoped>
/* 字号、行高、字重与参考页一致，模式菜单保持居中，面包屑与正文左侧对齐。 */
.iph-breadcrumbs{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:0 0 40px;font-size:14px;line-height:18px;color:var(--color-text-secondary,#787b86)}a{color:inherit;text-decoration:none}.iph-hero{display:flex;flex-direction:column;align-items:center;gap:12px;margin-bottom:60px}.iph-hero p{margin:0;font-size:24px;font-weight:600;line-height:28px}.iph-hero .iph-mode-title{font-family:EuclidCircularSemibold,-apple-system,BlinkMacSystemFont,'Trebuchet MS',Roboto,Ubuntu,sans-serif;font-size:56px;font-weight:600;line-height:64px;margin:0;letter-spacing:normal}.iph-hero .iph-mode-title button{font:inherit;color:inherit;line-height:inherit;display:flex;align-items:center;gap:8px;padding:0;border:0;background:transparent;cursor:pointer}.iph-menu-wrap{position:relative}.iph-menu{position:absolute;left:50%;top:calc(100% + 12px);transform:translateX(-50%);z-index:100;min-width:148px;padding:6px;border:1px solid #787b8640;border-radius:12px;background:var(--color-bg-primary);box-shadow:0 8px 28px #0003}.iph-menu a{display:block;padding:10px 14px;font-size:14px;line-height:20px;border-radius:6px}.iph-menu a:hover,.iph-menu a[aria-current=page]{background:color-mix(in srgb,var(--color-text-primary) 12%,var(--color-bg-primary))}button:focus-visible,a:focus-visible{outline:2px solid #2962ff;outline-offset:3px}@media(max-width:600px){.iph-breadcrumbs{margin-bottom:32px;font-size:12px;line-height:18px}.iph-hero{gap:8px;margin-bottom:40px}.iph-hero p{font-size:20px;line-height:28px}.iph-hero .iph-mode-title{font-size:40px;line-height:48px}.iph-hero svg{width:20px;height:20px}}
:global(.theme-dark .index-page-header .iph-hero){color:#fff}:global(.theme-light .index-page-header .iph-hero){color:#131722}
</style>

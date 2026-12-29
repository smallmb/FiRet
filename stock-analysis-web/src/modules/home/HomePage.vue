<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
const canvas=ref<HTMLCanvasElement>()
let ocean:{destroy():void}|undefined,disposed=false
onMounted(async()=>{
  document.title='FiReT — 市场分析'
  // 首页保留既有鲨鱼视觉引擎，由原生 Vue 生命周期管理画布。
  try{const engineUrl='/vendor/ascii-sharks/index.js';const module=await import(/* @vite-ignore */ engineUrl);if(!disposed&&canvas.value)ocean=new module.OceanEngine(canvas.value)}catch{/* 资源未就绪仍显示完整的首页标题与入口。 */}
})
onBeforeUnmount(()=>{disposed=true;ocean?.destroy()})
</script>
<template><main class="native-home" data-vue-page="home"><canvas ref="canvas" class="home-ocean" aria-hidden="true"/><div class="home-fade"/><section><h1>让每一次市场分析<br>更有依据</h1><p>汇聚股票市场数据、技术指标与新闻情绪，构建更全面的市场认知。</p><RouterLink class="home-action" to="/markets/china/">探索市场 <span>↗</span></RouterLink><small>数据驱动 · 智能分析 · 趋势洞察</small></section></main></template>
<style scoped>.native-home{height:100svh;min-height:640px;position:relative;overflow:hidden;background:var(--color-bg-primary,#000);color:var(--color-text-primary);display:grid;place-items:center;text-align:center}.home-ocean{position:absolute;inset:0;width:100%;height:100%;opacity:.8}.home-fade{position:absolute;inset:0;background:radial-gradient(ellipse at center,transparent,var(--color-bg-primary) 90%);pointer-events:none}.native-home section{position:relative;z-index:1;padding:calc(var(--site-header-height,64px) + 32px) 24px 60px;pointer-events:none}.native-home h1{font-family:-apple-system,BlinkMacSystemFont,'Trebuchet MS',Arial,sans-serif;font-size:clamp(44px,5.3vw,100px);line-height:1.08;font-weight:600;letter-spacing:-2.5px;margin:0 0 28px;text-wrap:balance}.native-home p{font-size:20px;line-height:28px;max-width:650px;margin:0 auto 32px}.home-action{pointer-events:auto;display:inline-flex;gap:24px;align-items:center;padding:18px 28px;border-radius:30px;background:var(--color-text-primary);color:var(--color-bg-primary);font-size:18px;font-weight:600;text-decoration:none;transition:transform .2s}.home-action:hover{transform:translateY(-2px)}.native-home small{display:block;font-size:14px;margin-top:24px;color:var(--color-text-secondary)}@media(max-width:600px){.native-home{min-height:550px}.native-home h1{letter-spacing:-1px}.native-home p{font-size:16px;line-height:24px;max-width:320px}}
</style>

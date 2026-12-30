<script setup lang="ts">
// 指数页只展示行情，地区切换由下方标签负责。
defineProps<{ regionLabel?: string }>()
</script>
<template>
  <header class="index-page-header">
    <nav class="iph-breadcrumbs" aria-label="面包屑导航">
      <RouterLink to="/markets/china/">市场</RouterLink><span>/</span><span>市场指数</span>
      <template v-if="regionLabel"><span>/</span><span aria-current="page">{{ regionLabel }}</span></template>
    </nav>
    <div class="iph-hero"><p>市场指数</p><h2 class="iph-mode-title">行情</h2></div>
  </header>
</template>
<style scoped>
.iph-breadcrumbs{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin:0 0 40px;font-size:14px;line-height:18px;color:var(--color-text-secondary,#787b86)}a{color:inherit;text-decoration:none}.iph-hero{display:flex;flex-direction:column;align-items:center;gap:12px;margin-bottom:60px}.iph-hero p{margin:0;font-size:24px;font-weight:600;line-height:28px}.iph-hero .iph-mode-title{font-family:EuclidCircularSemibold,-apple-system,BlinkMacSystemFont,'Trebuchet MS',Roboto,Ubuntu,sans-serif;font-size:56px;font-weight:600;line-height:64px;margin:0;letter-spacing:normal}a:focus-visible{outline:2px solid #2962ff;outline-offset:3px}@media(max-width:600px){.iph-breadcrumbs{margin-bottom:32px;font-size:12px;line-height:18px}.iph-hero{gap:8px;margin-bottom:40px}.iph-hero p{font-size:20px;line-height:28px}.iph-hero .iph-mode-title{font-size:40px;line-height:48px}}
:global(.theme-dark .index-page-header .iph-hero){color:#fff}:global(.theme-light .index-page-header .iph-hero){color:#131722}
</style>

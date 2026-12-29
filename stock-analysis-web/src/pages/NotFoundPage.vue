<template>
  <!-- 无效或已移除的内容保留公共导航，用户可直接返回现有市场页面。 -->
  <main class="native-not-found" data-vue-page="not-found"><h1>页面不存在</h1><RouterLink to="/markets/china/">返回市场</RouterLink></main>
</template>
<style scoped>
.native-not-found{min-height:70dvh;padding:calc(var(--site-header-height,64px) + 100px) 40px 80px;box-sizing:border-box;text-align:center;background:var(--color-bg-primary);color:var(--color-text-primary)}h1{font-size:36px;line-height:44px;font-weight:600;margin:0 0 32px}a{display:inline-block;padding:12px 24px;border-radius:24px;color:var(--color-bg-primary);background:var(--color-text-primary);text-decoration:none}
</style>

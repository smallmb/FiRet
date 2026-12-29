<script setup lang="ts">
import { Globe } from '@lucide/vue'

// 保留站点既有声明，地区页面无需额外加载旧模板的样式资源。
const notices = [
  "本项目仅用于学习与演示，不构成投资建议。页面行情、财务及资讯数据可能来自第三方或公开来源，也可能为静态快照或模拟数据；具体来源与更新时间以页面实际标注为准。",
  "第三方数据、开源组件及引用素材的权利归各自权利人所有，获取、使用、展示与传播须遵守相关许可；未经许可不得复制或再分发。",
  "本项目原创代码、文档及独立开发成果的著作权归项目开发者所有。页面结构与视觉参考交易视界公开页面；相关名称、商标及原始内容权利归各自权利人。本项目与交易视界无关联或背书。"
]
</script>
<template>
  <footer class="region-view border-0 border-t border-solid border-subtle/20 bg-surface font-sans text-subtle">
    <div class="mx-auto max-w-[2000px] px-4 py-10 md:px-8 xl:px-10">
      <div class="mb-6 flex items-center justify-between">
        <RouterLink to="/" aria-label="FiReT 首页" class="text-2xl font-bold"><span class="text-ink">FiReT</span></RouterLink>
        <span class="inline-flex items-center gap-2 text-sm"><Globe :size="16"/>简体中文</span>
      </div>
      <div class="grid gap-2 text-xs leading-5">
        <p v-for="notice in notices" :key="notice">{{ notice }}</p>
      </div>
    </div>
  </footer>
</template>

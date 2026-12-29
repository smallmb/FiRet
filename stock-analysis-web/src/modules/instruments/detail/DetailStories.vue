<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
import SectionLink from '../../../components/ui/SectionLink.vue'
// 文章跳转保留各自的阅读器和原始发布时间。
defineProps<{items:{id:string|number;title:string;publisher?:string|null;published_at?:string|null;to:RouteLocationRaw}[];more?:RouteLocationRaw;busy:boolean}>()
</script>
<template>
  <section :aria-busy="busy">
    <SectionLink small title="新闻" :to="more"/>
    <div class="mt-5 grid gap-x-8 md:grid-cols-2 xl:grid-cols-3">
      <RouterLink v-for="item in items" :key="item.id" :to="item.to"
        class="group -mx-3 rounded-xl p-3 hover:bg-hovered focus-visible:bg-hovered">
        <span class="text-sm text-subtle">{{ item.published_at?.slice(0,16).replace('T',' ') }} · {{ item.publisher }}</span>
        <strong class="mt-2 line-clamp-3 text-lg leading-7 font-medium text-ink group-hover:text-focus">{{ item.title }}</strong>
      </RouterLink>
      <p v-if="!items.length" role="status">{{ busy?'正在加载新闻…':'最近新闻中暂无直接关联报道' }}</p>
    </div>
  </section>
</template>

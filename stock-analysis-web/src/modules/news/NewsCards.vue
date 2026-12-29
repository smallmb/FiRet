<script setup lang="ts">
import type { RouteLocationRaw } from 'vue-router'
import NewsMeta from './NewsMeta.vue'
import type { DisplayNewsItem } from './duplicate-stories'

// 分类列表与概览复用同一份新闻元信息。
defineProps<{ items: DisplayNewsItem[]; now: number; list: boolean; href: (item: DisplayNewsItem) => RouteLocationRaw }>()
</script>
<template>
  <div :class="list ? 'flex flex-col divide-y divide-current/10' : 'grid grid-cols-1 gap-x-16 gap-y-8 md:grid-cols-2 xl:grid-cols-3 min-[120rem]:grid-cols-4'">
    <RouterLink v-for="item in items" :key="item.id" :to="href(item)" class="no-card -mx-2 rounded-lg px-2 hover:bg-hovered focus-visible:bg-hovered" :class="list ? 'py-4' : '-my-2 py-2'">
      <article data-qa-id="news-headline-card" class="flex flex-col gap-2" :class="{ 'lg:grid lg:grid-cols-[340px_1fr]': list }">
        <NewsMeta :item="item" :now="now" />
        <h3 class="line-clamp-3 text-base/6 font-medium wrap-anywhere">{{ item.title }}</h3>
      </article>
    </RouterLink>
  </div>
</template>

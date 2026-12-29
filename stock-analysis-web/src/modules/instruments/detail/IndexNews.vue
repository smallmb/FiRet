<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter, type LocationQueryRaw } from 'vue-router'
import NewsArticle from '../../news/NewsArticle.vue'
import type { ReaderNewsItem } from '../../news/reader-types'
import DetailStories from './DetailStories.vue'

// 直接在指数新闻页阅读，保留指数路由和原始证券关联。
const props = defineProps<{
  items: ReaderNewsItem[]
  busy: boolean
  compact: boolean
  to: {path:string; query: LocationQueryRaw}
}>()
const route = useRoute()
const router = useRouter()
const current = computed(() => props.compact ? undefined : props.items.find(item => item.id === route.query.article))
const articleLink = (article: string) => ({ path: props.to.path, query: {...props.to.query, article} })
const stories = computed(() => props.items.slice(0, props.compact ? 6 : undefined)
  .map(item => ({ ...item, to: articleLink(item.id) })))
function copy() {
  void navigator.clipboard.writeText(location.href)
}
</script>
<template>
  <section v-if="current">
    <RouterLink :to="to" class="mb-5 inline-block text-focus">‹ 返回指数新闻</RouterLink>
    <NewsArticle :key="current.id" :item="current" :latest="items" @copy="copy"
      @select="id=>router.push(articleLink(id))"
      @symbol="code=>router.push('/symbols/'+code.replace(':','-')+'/')"/>
  </section>
  <DetailStories v-else :items="stories" :busy="busy" :more="compact?to:undefined"/>
</template>

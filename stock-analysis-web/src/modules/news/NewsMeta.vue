<script setup lang="ts">
import StockAvatar from '../market/region/StockAvatar.vue'
import type { DisplayNewsItem } from './duplicate-stories'
import { newsDate } from './reader-model'

const props = defineProps<{ item: DisplayNewsItem; now: number }>()
// 仅当天的精确发布时间使用相对时间，日期级公告始终显示原日期。
function timeLabel(item: DisplayNewsItem) {
  const minutes = Math.floor((props.now - Date.parse(item.published_at || '')) / 60000)
  if (item.publication_precision !== 'date' && minutes >= 0 && minutes < 1440) {
    return minutes < 1 ? '刚刚' : minutes < 60 ? minutes + '分钟前' : Math.floor(minutes / 60) + '小时前'
  }
  return newsDate(item.published_at, true, item.publication_precision === 'date')
}
</script>
<template>
        <span class="flex flex-wrap items-center gap-x-2 text-sm/5 text-subtle">
          <span v-if="item.symbols.length" class="flex -space-x-1">
            <StockAvatar v-for="symbol in item.symbols.slice(0, 4)" :key="symbol.code"
              :symbol="symbol.code" :name="symbol.name" :src="symbol.logo_url" class="inline-flex size-5 items-center justify-center bg-hovered text-xs ring-1 ring-surface"/>
          </span>
          <time :datetime="item.published_at || undefined">{{ timeLabel(item) }}</time>
          <span>·</span><span>{{ item.publisher }}</span>
          <span v-if="item.duplicate_count">同题合并 {{ item.duplicate_count }} 条</span>
        </span>
</template>

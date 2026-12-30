<script setup lang="ts" generic="T">
import { computed } from 'vue'
import { Primitive } from 'reka-ui'
import SkeletonBlock from '../../../components/ui/SkeletonBlock.vue'
import type { Region } from './api'

// 各区块独立显示首次加载、重试、空结果和刷新失败状态，并在骨架与真实内容间平滑淡入。
const props = defineProps<{
  query: { data?: T; error: string; busy: boolean; refresh: (market: Region) => Promise<void> }
  market: Region
  isEmpty?: (data: T) => boolean
  emptyText?: string
}>()
// 数组和带统计信息的对象分别按实际业务数据判断空结果。
const hasData = computed(() => {
  const data = props.query.data
  return data != null && !(props.isEmpty?.(data) ?? (Array.isArray(data) && data.length === 0))
})
</script>
<template>
  <div :aria-busy="query.busy" class="min-w-0">
    <p role="status" v-if="query.error" class="py-4 text-sm text-subtle">
      {{ query.error }}
      <Primitive as="button" class="border-0 bg-transparent text-focus" :disabled="query.busy" @click="query.refresh(market)">重试</Primitive>
    </p>
    <Transition name="firet-fade" mode="out-in">
      <div v-if="hasData" key="content" class="min-w-0">
        <slot :data="query.data!" />
      </div>
      <div v-else-if="!query.error && query.busy" key="loading" class="min-w-0">
        <slot name="loading">
          <div class="space-y-3 py-5" role="status" aria-label="正在加载数据">
            <SkeletonBlock width="38%" height="18px" />
            <SkeletonBlock width="100%" height="14px" />
            <SkeletonBlock width="84%" height="14px" />
          </div>
        </slot>
      </div>
      <p v-else-if="!query.error" key="empty" role="status" class="py-6 text-sm text-subtle">{{ emptyText || '暂无数据' }}</p>
    </Transition>
  </div>
</template>

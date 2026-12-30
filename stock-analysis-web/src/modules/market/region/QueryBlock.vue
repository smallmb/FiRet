<script setup lang="ts" generic="T">
import { Primitive } from 'reka-ui'
import type { Region } from './api'

// 各区块独立显示首次加载、重试、空结果和刷新失败状态。
defineProps<{ query: { data?: T; error: string; busy: boolean; refresh: (market: Region) => Promise<void> }; market: Region }>()
</script>
<template>
  <div :aria-busy="query.busy" class="min-w-0">
    <p role="status" v-if="query.error" class="py-4 text-sm text-subtle">
      {{ query.error }}
      <Primitive as="button" class="border-0 bg-transparent text-focus" :disabled="query.busy" @click="query.refresh(market)">重试</Primitive>
    </p>
    <slot v-if="query.data != null && (!Array.isArray(query.data) || query.data.length)" :data="query.data" />
    <template v-else-if="!query.error && query.busy">
      <slot name="loading">
        <p role="status" class="py-6 text-sm text-subtle">正在加载…</p>
      </slot>
    </template>
    <p v-else-if="!query.error" role="status" class="py-6 text-sm text-subtle">暂无数据</p>
  </div>
</template>

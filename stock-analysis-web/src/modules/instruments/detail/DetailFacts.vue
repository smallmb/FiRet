<script setup lang="ts">
// 统一证券信息的标签、数值和窄屏排版。
defineProps<{ rows: [string,string][] }>()
</script>
<template>
  <dl class="mt-6 mb-0 grid min-w-0 grid-cols-2 gap-x-5 gap-y-6 md:grid-cols-4">
    <div v-for="[label,value] in rows" :key="label" class="min-w-0">
      <dt class="text-sm text-subtle md:text-base">{{ label }}</dt>
      <dd class="m-0 pt-1 text-lg font-medium text-ink wrap-anywhere md:text-[22px]">{{ value }}</dd>
    </div>
  </dl>
</template>

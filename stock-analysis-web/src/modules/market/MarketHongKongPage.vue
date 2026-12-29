<script setup lang="ts">
// 路由直接装配市场组件，不经过静态页面加载器。
import RegionOverview from './region/RegionOverview.vue'
</script>
<template>
  <RegionOverview market="HKEX"/>
</template>

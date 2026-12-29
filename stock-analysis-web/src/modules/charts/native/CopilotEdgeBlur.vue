<script setup lang="ts">
defineProps<{ edge: 'top' | 'bottom' }>()
</script>

<template>
  <!-- 多层背景模糊从栏边向正文逐渐减弱，控件本身不参与模糊。 -->
  <div class="edge-blur" :class="edge" aria-hidden="true">
    <span class="blur-light" />
    <span class="blur-medium" />
    <span class="blur-strong" />
    <span class="edge-tint" />
  </div>
</template>

<style scoped>
.edge-blur {
  position: absolute;
  left: 0;
  right: 0;
  z-index: -1;
  pointer-events: none;
}
.top {
  --fade-direction: to bottom;
  top: 0;
  height: calc(100% + 54px);
}
.bottom {
  --fade-direction: to top;
  bottom: 0;
  height: calc(100% + 64px);
}
.edge-blur span {
  position: absolute;
  inset: 0;
  pointer-events: none;
}
/* 各层采用不同模糊半径，使用渐变混合以减少分段边界。 */
.blur-light {
  backdrop-filter: blur(3px);
  -webkit-backdrop-filter: blur(3px);
  mask-image: linear-gradient(var(--fade-direction), #000 0%, #000 48%, transparent 100%);
}
.blur-medium {
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  mask-image: linear-gradient(var(--fade-direction), #000 0%, #000 32%, transparent 75%);
}
.blur-strong {
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
  mask-image: linear-gradient(var(--fade-direction), #000 0%, #000 12%, transparent 52%);
}
.edge-tint {
  background: linear-gradient(var(--fade-direction),
    color-mix(in srgb, var(--ai-bg) 90%, transparent) 0%,
    color-mix(in srgb, var(--ai-bg) 65%, transparent) 35%,
    color-mix(in srgb, var(--ai-bg) 18%, transparent) 68%, transparent 100%);
}
</style>

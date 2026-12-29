<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { Primitive, ScrollAreaRoot, ScrollAreaViewport, ScrollAreaScrollbar, ScrollAreaThumb } from 'reka-ui'
import { ChevronLeft, ChevronRight } from '@lucide/vue'
defineProps<{ label: string }>()
const viewport = ref<InstanceType<typeof ScrollAreaViewport>>()
const rail = ref<HTMLElement>()
const previous = ref(false)
const next = ref(false)

// 按实际卡片间距整页滚动，触摸滑动与键盘聚焦也同步更新箭头状态。
function update() {
  const host = viewport.value?.viewportElement
  if (!host) return
  previous.value = host.scrollLeft > 1
  next.value = host.scrollLeft + host.clientWidth < host.scrollWidth - 1
}
function move(direction: number) {
  const host = viewport.value?.viewportElement
  const first = rail.value?.firstElementChild
  const second = first?.nextElementSibling
  if (!host || !first || !second) return
  const stride = second.getBoundingClientRect().left - first.getBoundingClientRect().left
  if (stride <= 0) return
  host.scrollBy({
    left: direction * Math.max(1, Math.round(host.clientWidth / stride)) * stride,
    behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
  })
}
const resize = new ResizeObserver(update)
onMounted(() => {
  if (viewport.value?.viewportElement) resize.observe(viewport.value.viewportElement)
  if (rail.value) resize.observe(rail.value)
  update()
})
onBeforeUnmount(() => resize.disconnect())
</script>
<template>
  <div class="relative mt-6 @container">
    <ScrollAreaRoot type="auto">
      <ScrollAreaViewport ref="viewport" class="w-full overscroll-x-contain" @scroll="update">
        <div ref="rail" class="flex gap-4 md:gap-8">
          <slot/>
        </div>
      </ScrollAreaViewport>
      <ScrollAreaScrollbar orientation="horizontal" class="flex h-1 opacity-0 hover:opacity-100">
        <ScrollAreaThumb class="rounded-full bg-subtle/40"/>
      </ScrollAreaScrollbar>
    </ScrollAreaRoot>
    <Primitive v-for="direction in [-1,1]" :key="direction" as="button" type="button"
      v-show="direction < 0 ? previous : next" :aria-label="direction < 0 ? '上一组' + label : '下一组' + label"
      class="absolute top-1/2 grid size-12 -translate-y-1/2 place-items-center rounded-full border-0 bg-hovered text-subtle shadow-md hover:text-ink"
      :class="direction < 0 ? 'left-0 md:-left-4' : 'right-0 md:-right-4'" @click="move(direction)">
      <component :is="direction < 0 ? ChevronLeft : ChevronRight" :size="22"/>
    </Primitive>
  </div>
</template>

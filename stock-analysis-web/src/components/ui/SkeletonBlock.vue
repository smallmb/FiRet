<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  width?: string
  height?: string
  radius?: string
  circle?: boolean
  pill?: boolean
  inline?: boolean
}>(), {
  width: '100%',
  height: '16px',
  radius: '6px',
  circle: false,
  pill: false,
  inline: false,
})

const style = computed(() => ({
  width: props.width,
  height: props.circle ? props.width : props.height,
  borderRadius: props.circle || props.pill ? '9999px' : props.radius,
}))
</script>

<template>
  <component
    :is="inline ? 'span' : 'div'"
    class="firet-skel"
    :class="{ 'firet-skel--inline': inline }"
    :style="style"
    aria-hidden="true"
  />
</template>

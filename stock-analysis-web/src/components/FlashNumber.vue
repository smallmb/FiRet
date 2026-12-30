<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { quoteFlash, reducedMotion } from '../platform/preferences'
import { resolveTickDirection, splitChangedSuffix, type FlashDirection } from '../platform/quote-flash'

const props = withDefaults(defineProps<{
  /** 参与涨跌方向比较的原始数值 */
  value: number | null | undefined
  /** 格式化后的展示文本 */
  text: string
  /** 标的身份标识；切换标的时静默重置基线，不触发误闪 */
  identity?: string
  /** digits: 仅闪烁变化尾数（价格用）；tint: 柔和背景光晕脉冲（已有颜色的涨跌幅用） */
  mode?: 'digits' | 'tint'
  /** 闪烁持续时长（毫秒） */
  duration?: number
}>(), {
  identity: '',
  mode: 'digits',
  duration: 950,
})

const prefix = ref(props.text)
const changed = ref('')
const flashDir = ref<FlashDirection>(null)
const flashSeq = ref(0)

let prevIdentity = props.identity
let prevValue = props.value
let prevText = props.text
let timer: ReturnType<typeof setTimeout> | undefined

function clearFlash(currentText: string): void {
  if (timer) {
    clearTimeout(timer)
    timer = undefined
  }
  prefix.value = currentText
  changed.value = ''
  flashDir.value = null
}

function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined'
    && typeof window.matchMedia === 'function'
    && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

watch(
  [() => props.identity, () => props.value, () => props.text],
  ([nextIdentity, nextValue, nextText]) => {
    // 切换证券或市场时静默重置基线，避免不同标的间误触发闪烁。
    if (nextIdentity !== prevIdentity) {
      prevIdentity = nextIdentity
      prevValue = nextValue
      prevText = nextText
      clearFlash(nextText)
      return
    }

    const dir = quoteFlash.value && !reducedMotion.value && !prefersReducedMotion()
      ? resolveTickDirection(prevValue, nextValue)
      : null

    if (dir && prevText && nextText && prevText !== nextText) {
      const segments = props.mode === 'tint'
        ? { prefix: '', changed: nextText }
        : splitChangedSuffix(prevText, nextText)

      if (segments.changed) {
        if (timer) clearTimeout(timer)
        prefix.value = segments.prefix
        changed.value = segments.changed
        flashDir.value = dir
        flashSeq.value += 1
        timer = setTimeout(() => clearFlash(props.text), props.duration)
      } else {
        clearFlash(nextText)
      }
    } else if (nextText !== prevText || !flashDir.value) {
      clearFlash(nextText)
    }

    prevValue = nextValue
    prevText = nextText
  },
)

onBeforeUnmount(() => {
  if (timer) clearTimeout(timer)
})
</script>

<template>
  <span class="flash-num" :style="{ '--flash-duration': `${duration}ms` }">
    <template v-if="flashDir && changed">
      <span v-if="prefix">{{ prefix }}</span><span
        :key="flashSeq"
        class="flash-part"
        :class="[
          mode === 'tint' ? 'is-tint' : 'is-digits',
          flashDir === 'up' ? 'is-up' : 'is-down',
        ]"
      >{{ changed }}</span>
    </template>
    <template v-else>{{ text }}</template>
  </span>
</template>

<style scoped>
.flash-num {
  display: inline;
  font-variant-numeric: tabular-nums;
}

.flash-part {
  display: inline;
  border-radius: 3px;
}

.flash-part.is-digits.is-up {
  animation: firet-digits-up var(--flash-duration, 950ms) cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.flash-part.is-digits.is-down {
  animation: firet-digits-down var(--flash-duration, 950ms) cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.flash-part.is-tint.is-up {
  padding-inline: 2px;
  margin-inline: -2px;
  animation: firet-tint-up var(--flash-duration, 950ms) cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.flash-part.is-tint.is-down {
  padding-inline: 2px;
  margin-inline: -2px;
  animation: firet-tint-down var(--flash-duration, 950ms) cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

@keyframes firet-digits-up {
  0%, 42% {
    color: var(--color-up, #f23645);
  }
  100% {
    color: inherit;
  }
}

@keyframes firet-digits-down {
  0%, 42% {
    color: var(--color-down, #089981);
  }
  100% {
    color: inherit;
  }
}

@keyframes firet-tint-up {
  0%, 35% {
    background-color: color-mix(in srgb, var(--color-up, #f23645) 22%, transparent);
  }
  100% {
    background-color: transparent;
  }
}

@keyframes firet-tint-down {
  0%, 35% {
    background-color: color-mix(in srgb, var(--color-down, #089981) 22%, transparent);
  }
  100% {
    background-color: transparent;
  }
}

@media (prefers-reduced-motion: reduce) {
  .flash-part.is-digits.is-up,
  .flash-part.is-digits.is-down,
  .flash-part.is-tint.is-up,
  .flash-part.is-tint.is-down {
    animation: none;
  }
}
</style>

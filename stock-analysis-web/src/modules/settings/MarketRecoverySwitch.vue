<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Primitive, SwitchRoot, SwitchThumb } from 'reka-ui'
import { requestRaw } from '../../platform/http'

const enabled = ref<boolean>()
const busy = ref(false)
const error = ref('')

// 采集器与设置页共用后端持久化的开关，保存失败时不显示未确认的状态。
async function syncSetting(value?: boolean) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const { data } = await requestRaw<{ enabled: boolean }>({
      url: '/collectors/recovery',
      method: value === undefined ? 'GET' : 'PUT',
      headers: { 'X-FiReT-Settings': '1' },
      data: value === undefined ? undefined : { enabled: value },
    })
    if (typeof data.enabled !== 'boolean') throw new Error()
    enabled.value = data.enabled
  } catch {
    error.value = value === undefined ? '无法读取采集设置' : '保存失败，请重试'
  } finally {
    busy.value = false
  }
}

onMounted(() => syncSetting())
</script>

<template>
  <div class="flex items-center justify-between gap-6">
    <div>
      <h2 id="market-recovery-label" class="text-lg font-semibold">启动后自动恢复行情</h2>
      <p class="mt-2 text-sm text-neutral-500">分批补采股票和指数的近期分时及日线，优先恢复最近查看的股票。关闭后仍按计划采集新行情。</p>
      <p v-if="error" role="alert" class="mt-2 text-sm text-red-400">{{ error }}</p>
    </div>
    <SwitchRoot v-if="enabled !== undefined" :model-value="enabled" :disabled="busy"
      aria-labelledby="market-recovery-label" @update:model-value="syncSetting"
      class="flex h-6 w-11 shrink-0 cursor-pointer items-center box-border rounded-full border-0 bg-neutral-600 p-0.5 transition-colors data-[state=checked]:bg-blue-600 disabled:opacity-60">
      <SwitchThumb class="size-5 rounded-full bg-white transition-transform data-[state=checked]:translate-x-5" />
    </SwitchRoot>
    <Primitive as="button" v-else-if="!busy" type="button" class="shrink-0 text-blue-400" @click="syncSetting()">重试</Primitive>
  </div>
</template>

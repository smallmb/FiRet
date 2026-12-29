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
  <div class="recovery-setting">
    <div>
      <h2 id="market-recovery-label">启动后自动恢复行情</h2>
      <p>分批补采股票和指数的近期分时及日线，优先恢复最近查看的股票。关闭后仍按计划采集新行情。</p>
      <p v-if="error" role="alert" class="error">{{ error }}</p>
    </div>
    <SwitchRoot v-if="enabled !== undefined" :model-value="enabled" :disabled="busy"
      aria-labelledby="market-recovery-label" @update:model-value="syncSetting"
      class="recovery-switch">
      <SwitchThumb class="recovery-thumb" />
    </SwitchRoot>
    <Primitive as="button" v-else-if="!busy" type="button" class="shrink-0 text-blue-400" @click="syncSetting()">重试</Primitive>
  </div>
</template>

<style scoped>
.recovery-setting { display: flex; align-items: center; justify-content: space-between; gap: 20px; }
h2 { margin: 0; font-size: 18px; font-weight: 600; }
p { margin: 4px 0 0; color: var(--color-text-secondary, #787b86); }
.error { color: #d33047; }
.recovery-switch { display: flex; align-items: center; flex-shrink: 0; width: 40px; height: 24px; padding: 2px; border: 0; border-radius: 12px; background: #787b8670; cursor: pointer; }
.recovery-switch[data-state=checked] { background: #2962ff; }
.recovery-thumb { width: 20px; height: 20px; border-radius: 50%; background: #fff; transition: transform .15s; }
.recovery-thumb[data-state=checked] { transform: translateX(16px); }
.recovery-switch:disabled { opacity: .6; cursor: default; }
</style>

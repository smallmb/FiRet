// 自动模式不发送推理参数，其余档位交给 AI SDK 转换为服务商参数。
export const reasoningOptions = [
  { value: 'auto', label: '自动', description: '使用模型默认设置' },
  { value: 'none', label: '关闭', description: '模型支持时关闭思考' },
  { value: 'low', label: '低', description: '优先响应速度' },
  { value: 'medium', label: '中', description: '平衡速度与思考深度' },
  { value: 'high', label: '高', description: '投入更多推理计算' },
] as const

export type ReasoningEffort = typeof reasoningOptions[number]['value']
const storageKey = 'firet.copilot.reasoning'

export function loadReasoningEffort(): ReasoningEffort {
  const saved = localStorage.getItem(storageKey)
  return reasoningOptions.find(option => option.value === saved)?.value ?? 'auto'
}

export function saveReasoningEffort(value: ReasoningEffort) {
  localStorage.setItem(storageKey, value)
}

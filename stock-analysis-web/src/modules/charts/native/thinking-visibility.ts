// 工具和推理片段之间可能出现空文本，判断时跳过这些占位内容。
type ThinkingPart = {
  readonly type: string
  readonly id?: string
  readonly toolCallId?: string
  readonly text?: string
}

function lastActivity(parts: readonly ThinkingPart[]) {
  for (let index = parts.length - 1; index >= 0; index--) {
    const part = parts[index]!
    if (part.type === 'reasoning' || part.type === 'tool-call'
      || (part.type === 'text' && !!part.text?.trim())) return part
  }
  return undefined
}

// 推理文本持续变化，使用 SDK 的分组状态识别运行中的推理。
export function isActiveThinkingGroup(
  messageRunning: boolean, messageParts: readonly ThinkingPart[], groupParts: readonly ThinkingPart[],
  groupRunning: boolean,
) {
  const last = lastActivity(messageParts)
  const groupLast = lastActivity(groupParts)
  if (!messageRunning || !last || !groupLast || last.type !== groupLast.type) return false
  if (last.type === 'reasoning') return groupRunning
  return last.type === 'tool-call' && !!last.toolCallId && last.toolCallId === groupLast.toolCallId
}

// 首个片段到达前，空文本占位也应保留点阵。
export function isWaitingForActivity(messageRunning: boolean, parts: readonly ThinkingPart[]) {
  return messageRunning && !lastActivity(parts)
}

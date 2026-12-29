// 分栏为主页面保留空间，并限制助手的最大宽度。
export const COPILOT_SPLIT_DEFAULT = 360
export const COPILOT_SPLIT_MIN = 280

export function splitMaxWidth(viewportWidth: number): number {
  return Math.max(COPILOT_SPLIT_MIN, Math.min(640, Math.floor(viewportWidth * 0.45), viewportWidth - 480))
}

export function clampSplitWidth(width: number, viewportWidth: number): number {
  return Math.round(Math.max(COPILOT_SPLIT_MIN, Math.min(splitMaxWidth(viewportWidth), width)))
}

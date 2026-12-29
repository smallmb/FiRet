import { onBeforeUnmount, onMounted } from 'vue'

// 导航、搜索和主题由 Vue 组件拥有；外壳只在挂载时启用统一的链接跳转。
export function useSiteChrome(_onError: (message: string) => void, onReady: () => void): void {
  onMounted(() => { document.documentElement.lang = 'zh-CN'; document.documentElement.dataset.replicaInteractionsReady = 'true'; onReady() })
  onBeforeUnmount(() => { delete document.documentElement.dataset.replicaInteractionsReady })
}

import type { RouteRecordRaw } from 'vue-router'

// 运行时和路由检查共用同一份记录，旧收藏也进入 Vue 阅读区。
export const newsRoutes: RouteRecordRaw[] = [
    { path: '/news-flow/', alias: '/news-flow/index.html', name: 'news-flow', component: () => import('./NewsFlowPage.vue') },
    {
      path: '/news/:section(top-stories|markets|corporate-activity|top-providers)?/:value?/',
      alias: '/news/:section(top-stories|markets|corporate-activity|top-providers)?/:value?/index.html',
      name: 'news-overview',
      component: () => import('./NewsOverviewPage.vue'),
    },
]

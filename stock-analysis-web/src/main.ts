import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { router } from './router/index'
import nativeRoutes from './pages/native-routes.json'
import './styles.css'

// 页面目录随应用打包，包含已恢复的原布局入口，避免首屏额外请求和目录缺失。
const routes = nativeRoutes
const app=createApp(App)
app.use(createPinia())
app.use(router)
app.provide('replica-routes',new Set<string>(routes))
app.mount('#app')

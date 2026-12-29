import type {RouteRecordRaw} from 'vue-router'
// 通用品种路由覆盖指数及其他保留品种的下钻页签。
export const genericInstrumentRoutes:RouteRecordRaw[]=[{path:'/symbols/:symbol/:tab(.*)*',name:'native-instrument',component:()=>import('./NativeInstrumentPage.vue')}]
export default genericInstrumentRoutes

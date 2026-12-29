<script setup lang="ts">
import { computed,nextTick,onBeforeUnmount,onMounted,ref,watch } from 'vue'
import { useRoute,useRouter } from 'vue-router'
import { Bot, Moon, Settings, Sun } from '@lucide/vue'
import { Primitive } from 'reka-ui'
import HeaderMenus from './HeaderMenus.vue'
import HeaderSearch from './HeaderSearch.vue'
import {headerGroups,type HeaderMenu} from './header-data'
import { copilotOpen, toggleCopilot } from '../modules/copilot/copilot-state'
import { colorTheme, toggleColorTheme } from '../platform/theme'
const route=useRoute(),router=useRouter(),shell=ref<HTMLElement>(),panel=ref<HTMLElement>()
const activeMenu=computed<HeaderMenu>(()=>route.path.startsWith('/news')?'news':route.path.startsWith('/symbols/')||route.path.startsWith('/markets/stocks-')?'stocks':'markets')
const openMenu=ref<HeaderMenu>(),group=ref(''),mobile=ref(false),search=ref(false)
const position=ref({left:'20px',top:'64px'})
let closing:ReturnType<typeof setTimeout>|undefined,anchor:HTMLElement|undefined,suppressFocus=false
const paths:Record<HeaderMenu,string>={markets:'/markets/china/',stocks:'/markets/stocks-china/',news:'/news/'}
// 菜单的开启、悬停延迟和焦点都由 Vue 状态管理，不再依赖旧 DOM 控制器。
function cancelClose(){if(closing)clearTimeout(closing)}
function dismiss(){cancelClose();openMenu.value=undefined;mobile.value=false}
function closeLater(){cancelClose();closing=setTimeout(()=>{openMenu.value=undefined},220)}
function positionMenus(){const rect=anchor?.getBoundingClientRect();const width=panel.value?.offsetWidth||760;position.value={left:mobile.value?'8px':`${Math.max(8,Math.min(rect?.left||20,innerWidth-width-8))}px`,top:`${Math.max(64,rect?.bottom||64)}px`}}
function show(menu:HeaderMenu,event?:Event){cancelClose();const target=event?.currentTarget as HTMLElement|undefined;anchor=target?.closest('li')?.querySelector('a')||target||anchor;if(openMenu.value!==menu){openMenu.value=menu;group.value=headerGroups[menu][0]?.id||''}void nextTick(positionMenus)}
function toggleMenu(menu:HeaderMenu,event:Event){if(openMenu.value===menu){dismiss();return}show(menu,event)}
function selectTopMenu(event:MouseEvent){const target=event.target as Element|null,link=target?.closest<HTMLAnchorElement>('a[data-main-menu-root-track-id]');if(!link||target?.closest('[role="button"]')||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;event.preventDefault();event.stopPropagation();dismiss();void router.push(paths[link.dataset.mainMenuRootTrackId as HeaderMenu]||'/')}
function focusTop(menu:HeaderMenu,event:FocusEvent){if(!suppressFocus && event.target instanceof HTMLAnchorElement)show(menu,event)}
function topKey(event:KeyboardEvent,menu:HeaderMenu){if(['ArrowDown','Enter',' '].includes(event.key)&&((event.target as HTMLElement).getAttribute('role')==='button'||event.key==='ArrowDown')){event.preventDefault();show(menu,event);void nextTick(()=>panel.value?.querySelector<HTMLElement>('a,button')?.focus())}}
function menuKey(event:KeyboardEvent){if(!['ArrowDown','ArrowUp','Home','End'].includes(event.key))return;const nodes=[...panel.value?.querySelectorAll<HTMLElement>('a,button')||[]].filter(node=>node.getClientRects().length);if(!nodes.length)return;event.preventDefault();const index=nodes.indexOf(document.activeElement as HTMLElement),next=event.key==='Home'?0:event.key==='End'?nodes.length-1:(index+(event.key==='ArrowDown'?1:-1)+nodes.length)%nodes.length;nodes[next]?.focus()}
function toggleMobile(){mobile.value=!mobile.value;if(mobile.value){show(activeMenu.value);void nextTick(positionMenus)}else dismiss()}
function openSearch(){dismiss();search.value=true}
function outside(event:PointerEvent){const target=event.target as Node;if(!shell.value?.contains(target)&&!panel.value?.contains(target))dismiss()}
function globalKey(event:KeyboardEvent){if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();openSearch()}else if(event.key==='Escape'){const restore=!!openMenu.value;dismiss();if(restore){suppressFocus=true;anchor?.focus({preventScroll:true});queueMicrotask(()=>{suppressFocus=false})}}}
watch(()=>route.fullPath,()=>{dismiss();search.value=false})
onMounted(()=>{document.addEventListener('pointerdown',outside);window.addEventListener('keydown',globalKey);window.addEventListener('resize',positionMenus);window.addEventListener('firet:dismiss-transient-overlays',dismiss)})
onBeforeUnmount(()=>{cancelClose();document.removeEventListener('pointerdown',outside);window.removeEventListener('keydown',globalKey);window.removeEventListener('resize',positionMenus);window.removeEventListener('firet:dismiss-transient-overlays',dismiss)})
</script>

<template>
  <!-- 公共页头只挂载一次，路由切换期间保留相同的 DOM 节点。 -->
<div class="tv-header tv-header__top js-site-header-container tv-header--sticky" ref="shell" data-site-header @click.capture="selectTopMenu"> <div class="tv-header__backdrop"></div>
<div class="tv-header__inner">
<div class="tv-header__area tv-header__area--logo-menu">
<button :aria-expanded="mobile" aria-haspopup="true" aria-label="打开菜单" @click="toggleMobile" class="tv-header__hamburger-menu js-header-main-menu-mobile-button">
<svg height="12" viewBox="0 0 18 12" width="18" xmlns="http://www.w3.org/2000/svg"><path d="M0 12h18v-2h-18v2zm0-5h18v-2h-18v2zm0-7v2h18v-2h-18z" fill="currentColor"></path></svg>
</button>
<span class="tv-header__logo">
<a aria-label="FiReT 首页" class="tv-header__link tv-header__link--logo js-header-context-menu" :href="'/'">
<span class="tv-header__icon">
<svg height="28" viewBox="0 0 36 28" width="36" xmlns="http://www.w3.org/2000/svg"><path d="M14 22H7V11H0V4h14v18zM28 22h-8l7.5-18h8L28 22z" fill="currentColor"></path><circle cx="20" cy="8" fill="currentColor" r="4"></circle></svg>
</span>
<span class="tv-header__logo-text">
<svg height="28" viewBox="0 0 147 28" width="147" xmlns="http://www.w3.org/2000/svg"><path d="M4.793 22.024h3.702V7.519h4.843V4.02H0v3.5h4.793v14.504zM13.343 22.024h3.474v-6.06c0-2.105 1.09-3.373 2.74-3.373.582 0 1.039.101 1.571.279V9.345a3.886 3.886 0 00-1.166-.152c-1.42 0-2.713.938-3.145 2.18V9.346h-3.474v12.679zM27.796 22.303c1.75 0 3.068-.888 3.652-1.7v1.42h3.474V9.346h-3.474v1.42c-.584-.811-1.902-1.699-3.652-1.699-3.372 0-5.959 3.043-5.959 6.618 0 3.576 2.587 6.619 5.96 6.619zm.736-3.17c-1.928 0-3.196-1.445-3.196-3.448 0-2.004 1.268-3.45 3.196-3.45 1.927 0 3.195 1.446 3.195 3.45 0 2.003-1.268 3.448-3.195 3.448zM43.193 22.303c1.75 0 3.068-.888 3.651-1.7v1.42h3.474V3.007h-3.474v7.76c-.583-.812-1.901-1.7-3.651-1.7-3.373 0-5.96 3.043-5.96 6.618 0 3.576 2.587 6.619 5.96 6.619zm.735-3.17c-1.927 0-3.195-1.445-3.195-3.448 0-2.004 1.268-3.45 3.195-3.45 1.927 0 3.195 1.446 3.195 3.45 0 2.003-1.268 3.448-3.195 3.448zM55.166 7.412a2.213 2.213 0 002.232-2.206A2.213 2.213 0 0055.166 3a2.224 2.224 0 00-2.206 2.206 2.224 2.224 0 002.206 2.206zm-1.724 14.612h3.474V9.49h-3.474v12.533zM59.998 22.024h3.474v-6.187c0-2.435 1.192-3.601 2.815-3.601 1.445 0 2.232 1.116 2.232 2.941v6.847h3.474v-7.43c0-3.296-1.826-5.528-4.894-5.528-1.649 0-2.942.71-3.627 1.724V9.345h-3.474v12.679zM80.833 18.65c-1.75 0-3.22-1.319-3.22-3.246 0-1.952 1.47-3.246 3.22-3.246 1.75 0 3.22 1.294 3.22 3.246 0 1.927-1.47 3.246-3.22 3.246zm-.406 8.85c3.88 0 6.822-1.978 6.822-6.543V9.268h-3.474v1.42C83.09 9.7 81.72 8.99 80.098 8.99c-3.322 0-5.985 2.84-5.985 6.415 0 3.55 2.663 6.39 5.985 6.39 1.623 0 2.992-.735 3.677-1.673v.862c0 2.029-1.344 3.474-3.398 3.474-1.42 0-2.84-.482-3.956-1.572l-1.902 2.586c1.445 1.395 3.702 2.029 5.908 2.029zM94.594 22.024h3.27L105.32 4.02h-4.057l-5.021 12.501L91.145 4.02h-3.981l7.43 18.004zM108.508 7.266a2.213 2.213 0 002.231-2.206 2.213 2.213 0 00-2.231-2.206c-1.192 0-2.207.988-2.207 2.206 0 1.217 1.015 2.206 2.207 2.206zm-1.725 14.758h3.474V9.345h-3.474v12.679zM119.248 22.303c2.662 0 4.691-1.116 5.883-2.84l-2.587-1.927c-.583.887-1.673 1.597-3.271 1.597-1.673 0-3.169-.938-3.372-2.637h9.483c.076-.533.051-.888.051-1.192 0-4.133-2.916-6.238-6.238-6.238-3.854 0-6.669 2.865-6.669 6.618 0 4.007 2.942 6.619 6.72 6.619zm-3.221-8.165c.33-1.547 1.775-2.207 3.069-2.207 1.293 0 2.561.685 2.865 2.207h-5.934zM138.45 22.024h3.449l4.184-12.679h-3.728l-2.383 8.114-2.587-8.114h-2.662l-2.561 8.114-2.409-8.114h-3.703l4.21 12.679h3.448l2.359-7.202 2.383 7.202z" fill="currentColor"></path></svg>
</span>
<span class="js-logo-pro"></span>
</a>
</span>
</div>
<div class="tv-header__middle-wrapper">
<div class="tv-header__middle-content">
<div class="tv-header__area tv-header__area--search">
<div class="tv-header-search-container">
<button aria-label="搜索" class="tv-header-search-container tv-header-search-container__button tv-header-search-container__button--full js-header-search-button" @click="openSearch">
<svg fill="currentColor" height="28" viewBox="0 0 28 28" width="28" xmlns="http://www.w3.org/2000/svg"><path d="M17.41 18.47a8.18 8.18 0 1 1 1.06-1.06L24 22.94 22.94 24zm1.45-6.29a6.68 6.68 0 1 1-13.36 0 6.68 6.68 0 0 1 13.36 0" fill-rule="evenodd"></path></svg>
<span class="tv-header-search-container__text">搜索</span>
</button>
<button aria-label="搜索" class="tv-header-search-container__button tv-header-search-container__button--simple js-header-search-button" @click="openSearch"><svg fill="currentColor" height="28" viewBox="0 0 28 28" width="28" xmlns="http://www.w3.org/2000/svg"><path d="M17.41 18.47a8.18 8.18 0 1 1 1.06-1.06L24 22.94 22.94 24zm1.45-6.29a6.68 6.68 0 1 1-13.36 0 6.68 6.68 0 0 1 13.36 0" fill-rule="evenodd"></path></svg></button>
</div> </div>
<nav class="tv-header__area tv-header__area--menu js-header-main-menu">
<ul class="tv-header__main-menu"> <li class="tv-header__main-menu-item" data-main-menu-dropdown-root-index="0" @mouseenter="show('markets',$event)" @mouseleave="closeLater" @focusin="focusTop('markets',$event)" @keydown="topKey($event,'markets')" :class="{ 'tv-header__main-menu-item--highlighted': activeMenu === 'markets' }">
<a data-main-menu-root-track-id="markets" :href="'/markets/'">市场<span :aria-expanded="openMenu==='markets'" aria-haspopup="true" aria-label="市场目录" @click.stop.prevent="toggleMenu('markets',$event)" class="tv-header__main-menu-item__chevron" role="button" tabindex="0">
<svg height="18" viewBox="0 0 18 18" width="18" xmlns="http://www.w3.org/2000/svg"><path d="M3.92 7.83 9 12.29l5.08-4.46-1-1.13L9 10.29l-4.09-3.6-.99 1.14Z" fill="currentColor"></path></svg>
</span>
</a>
</li> <li class="tv-header__main-menu-item" data-main-menu-dropdown-root-index="1" @mouseenter="show('stocks',$event)" @mouseleave="closeLater" @focusin="focusTop('stocks',$event)" @keydown="topKey($event,'stocks')" :class="{ 'tv-header__main-menu-item--highlighted': activeMenu === 'stocks' }">
<a data-main-menu-root-track-id="stocks" :href="'/markets/stocks-china/'">股票<span :aria-expanded="openMenu==='stocks'" aria-haspopup="true" aria-label="产品目录" @click.stop.prevent="toggleMenu('stocks',$event)" class="tv-header__main-menu-item__chevron" role="button" tabindex="0">
<svg height="18" viewBox="0 0 18 18" width="18" xmlns="http://www.w3.org/2000/svg"><path d="M3.92 7.83 9 12.29l5.08-4.46-1-1.13L9 10.29l-4.09-3.6-.99 1.14Z" fill="currentColor"></path></svg>
</span>
</a>
</li> <li class="tv-header__main-menu-item" data-main-menu-dropdown-root-index="2" @mouseenter="show('news',$event)" @mouseleave="closeLater" @focusin="focusTop('news',$event)" @keydown="topKey($event,'news')" :class="{ 'tv-header__main-menu-item--highlighted': activeMenu === 'news' }">
<a data-main-menu-root-track-id="news" :href="'/news/'">新闻<span :aria-expanded="openMenu==='news'" aria-haspopup="true" aria-label="社区目录" @click.stop.prevent="toggleMenu('news',$event)" class="tv-header__main-menu-item__chevron" role="button" tabindex="0">
<svg height="18" viewBox="0 0 18 18" width="18" xmlns="http://www.w3.org/2000/svg"><path d="M3.92 7.83 9 12.29l5.08-4.46-1-1.13L9 10.29l-4.09-3.6-.99 1.14Z" fill="currentColor"></path></svg>
</span>
</a>
</li> </ul>
</nav></div>
</div> <div class="tv-header__area tv-header__area--user">
<!-- 明暗主题可直接切换，无需账户。 -->

  <button :data-cursor-hint="colorTheme==='dark'?'切换为亮色主题':'切换为暗色主题'" :aria-description="colorTheme==='dark'?'切换为亮色主题':'切换为暗色主题'" type="button" class="theme-entry" :aria-label="colorTheme==='dark'?'切换为亮色主题':'切换为暗色主题'" @click="toggleColorTheme">
    <component :is="colorTheme==='dark'?Sun:Moon" :size="20" />
  </button>


  <Primitive data-cursor-hint="模型与数据源设置" aria-description="模型与数据源设置" as="button" type="button" class="settings-entry" aria-label="模型与数据源设置" @click="router.push('/settings')">
    <Settings :size="20" aria-hidden="true" />
  </Primitive>

<div class="js-offer-button" data-props-id="fCAJDE" data-render-mode="legacy">
<div class="tv-header__offer-button-container">

    <button :data-cursor-hint="copilotOpen?'收起 AI 助手':'展开 AI 助手'" :aria-description="copilotOpen?'收起 AI 助手':'展开 AI 助手'" type="button" class="ai-entry" aria-label="AI 助手" :aria-expanded="copilotOpen" @click="toggleCopilot">
      <Bot :size="20" aria-hidden="true" /><span>AI 助手</span>
    </button>

</div></div>
</div>
</div></div>

<Teleport to="body">
<div v-if="openMenu" ref="panel" class="native-header-panel" :class="{'mobile-header-panel':mobile}" :style="position" data-replica-menu :data-nav-label="openMenu" @mouseenter="cancelClose" @mouseleave="closeLater" @keydown="menuKey">
<nav v-if="mobile" class="mobile-top-tabs" aria-label="主导航"><button v-for="(label,key) in {markets:'市场',stocks:'股票',news:'新闻'}" :key="key" :aria-pressed="openMenu===key" @click="show(key)">{{label}}</button><button aria-label="关闭菜单" @click="dismiss">×</button></nav>
<HeaderMenus :menu="openMenu" :group="group" @select="group=$event" @navigate="dismiss"/>
</div>
</Teleport>
<HeaderSearch v-if="search" @close="search=false"/>
</template>
<style scoped>
/* 页头入口保持透明，悬停仅调整前景，不绘制方块底色。 */
.theme-entry, .settings-entry { display: grid; place-items: center; width: 34px; height: 34px; padding: 0; border: 0; background: transparent; color: var(--color-text-primary, inherit); cursor: pointer; }
.ai-entry { display: inline-flex; align-items: center; justify-content: center; gap: 7px; cursor: pointer; height: 34px; padding: 0 8px; border: 0; background: transparent; color: var(--color-text-primary, inherit); font: inherit; font-size: 13px; font-weight: 600; white-space: nowrap; }
.theme-entry, .settings-entry, .ai-entry { transition: color .15s ease, opacity .15s ease; }
.theme-entry:hover, .settings-entry:hover, .ai-entry:hover { opacity: .72; }
.ai-entry[aria-expanded=true] { color: #5278ff; }
.ai-entry { color: #5278ff; }
@media (prefers-reduced-motion: reduce) { .theme-entry, .settings-entry, .ai-entry { transition: none; } }
/* 公共导航保留既有位置与字阶，所有浮层独立于业务滚动区域。 */
.tv-header__main-menu-item>a{text-decoration:none!important}.native-header-panel{position:fixed;z-index:1100;box-sizing:border-box;max-width:calc(100vw - 16px);max-height:calc(100dvh - 72px);overflow:auto;border:1px solid #787b8630;border-radius:12px;background:var(--color-bg-primary,#000);color:var(--color-text-primary);box-shadow:0 10px 40px #0003;font-family:-apple-system,BlinkMacSystemFont,'Trebuchet MS',Arial,sans-serif}.mobile-top-tabs{display:flex;align-items:center;gap:8px;padding:12px;border-bottom:1px solid #787b8630}.mobile-top-tabs button{padding:8px 14px;background:transparent;color:inherit;border:0;border-radius:20px;font:inherit;cursor:pointer}.mobile-top-tabs button[aria-pressed=true]{background:#787b8630}.mobile-top-tabs button:last-child{margin-left:auto;font-size:24px}.mobile-header-panel{width:calc(100vw - 16px)}button:focus-visible{outline:2px solid #2962ff;outline-offset:2px}@media(min-width:1024px) and (max-width:1279px){.tv-header__area--menu{display:flex!important}.tv-header__hamburger-menu{display:none!important}.tv-header__middle-wrapper{margin-inline:auto!important}.tv-header__middle-content{gap:32px}.tv-header-search-container__button--full{width:180px}.tv-header__main-menu{gap:16px}}
/* 页头分栏后根据实际剩余宽度收缩控件，保留主题和助手入口。 */
@container site-header (max-width: 1100px) {
  .tv-header__inner { width: 100% !important; box-sizing: border-box; padding-inline: 12px !important; }
  .tv-header__middle-wrapper { flex: 1 1 auto; min-width: 0; margin: 0 !important; justify-content: center; }
  .tv-header__middle-content { flex: 0 1 auto; min-width: 0; margin: 0 !important; gap: 12px !important; }
  .tv-header__area--search { flex: 0 0 auto; }
  .tv-header-search-container__button--full { display: none !important; }
  .tv-header-search-container__button--simple { display: flex !important; }
  .tv-header__area--user { flex: none; margin-left: auto; }
}
@container site-header (min-width: 681px) and (max-width: 1100px) {
  .tv-header__area--menu { display: flex !important; height: 100%; }
  .tv-header__hamburger-menu { display: none !important; }
  .tv-header__main-menu { gap: 10px !important; }
  .tv-header__main-menu-item { height: 64px !important; }
}
@container site-header (min-width: 821px) and (max-width: 1100px) {
  .tv-header-search-container__button--full { display: flex !important; width: 150px !important; }
  .tv-header-search-container__button--simple { display: none !important; }
}
@container site-header (max-width: 680px) {
  .tv-header__area--menu { display: none !important; }
  .tv-header__hamburger-menu { display: flex !important; }
  .tv-header__middle-wrapper { justify-content: flex-end; }
}
@container site-header (max-width: 460px) {
  .ai-entry span { display: none; }
  .ai-entry { width: 34px; padding: 0; }
  .tv-header__middle-content { gap: 4px !important; }
}
</style>

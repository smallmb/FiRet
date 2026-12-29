<script setup lang="ts">
import {nextTick,onBeforeUnmount,onMounted,ref,watch} from 'vue'
import {stockHeaderTabs} from './header-model'
const props=defineProps<{slug:string;tab:string}>()
const nav=ref<HTMLElement>(),links:HTMLElement[]=[],underline=ref({left:'0px',width:'0px'})
let observer:ResizeObserver|undefined
// 只测量本组件的页签，窗口和内容滚动不会触发整页渲染。
function measure(){const index=stockHeaderTabs.findIndex(([key])=>key===props.tab),node=links[index];if(!node||!nav.value)return;underline.value={left:node.offsetLeft+'px',width:node.offsetWidth+'px'};if(node.offsetLeft<nav.value.scrollLeft||node.offsetLeft+node.offsetWidth>nav.value.scrollLeft+nav.value.clientWidth)nav.value.scrollTo({left:Math.max(0,node.offsetLeft-(nav.value.clientWidth-node.offsetWidth)/2),behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth'})}
function keys(e:KeyboardEvent,index:number){const n=stockHeaderTabs.length,next=e.key==='ArrowRight'?(index+1)%n:e.key==='ArrowLeft'?(index+n-1)%n:e.key==='Home'?0:e.key==='End'?n-1:-1;if(next<0)return;e.preventDefault();links[next]?.click();links[next]?.focus({preventScroll:true})}
watch(()=>props.tab,()=>void nextTick(measure))
onMounted(()=>{observer=new ResizeObserver(measure);if(nav.value)observer.observe(nav.value);void document.fonts.ready.then(measure);measure()})
onBeforeUnmount(()=>observer?.disconnect())
</script>
<template>
  <!-- 轨道和游标分开，长列表横向滚动时游标仍与当前页签同宽。 -->
  <nav ref="nav" class="relative mt-6 overflow-x-auto [scrollbar-width:none] md:mt-10" aria-label="证券页面">
    <div class="flex w-max min-w-full gap-5 border-0 border-b-[3px] border-solid border-subtle/30 md:gap-6">
      <RouterLink v-for="([key,title],i) in stockHeaderTabs" :key="key"
        :ref="el=>{if(el)links[i]=(el as unknown as {$el:HTMLElement}).$el}"
        :to="`/symbols/${slug}/${key?key+'/':''}`"
        :aria-current="tab===key?'page':undefined" @keydown="keys($event,i)"
        class="relative flex h-8 shrink-0 items-center whitespace-nowrap text-sm font-semibold text-subtle hover:text-ink focus-visible:text-ink md:text-base">
        <span :class="{'text-ink':tab===key}">{{ title }}</span>
      </RouterLink>
    </div>
    <span class="pointer-events-none absolute bottom-0 h-[3px] rounded-full bg-ink motion-safe:transition-[left,width]" :style="underline" aria-hidden="true"/>
  </nav>
</template>

<script setup lang="ts">
import { ref, onBeforeUnmount } from 'vue'
import { PopoverRoot, PopoverTrigger, PopoverPortal, PopoverContent, PopoverClose, Primitive } from 'reka-ui'
import { ChevronDown, X, Copy, Check } from '@lucide/vue'
import { getListingProducts, type ListingProduct } from './header-api'
import { stockHeaderIdentity } from './header-model'

const props=defineProps<{symbol:string;market:string;exchange:string;currency:string}>()
const rows=ref<ListingProduct[]>([])
const controller=new AbortController()
const copied=ref('')
const busy=ref(false)
const error=ref('')
const path=(row:ListingProduct)=>'/symbols/'+row.exchange+'-'+row.code+'/'
// 弹层仅在打开时请求上市资料，关闭或离开证券时由组件清理。
async function load(open:boolean){
  if(!open||busy.value||rows.value.length)return
  busy.value=true
  error.value=''
  try{rows.value=await getListingProducts(props.symbol,controller.signal)}
  catch(err){
    if(!controller.signal.aborted){
      console.warn('[StockHeaderProducts] Failed to load listing products:',err)
      error.value='上市资料暂不可用'
    }
    rows.value=[]
  }
  finally{busy.value=false}
}
async function copy(isin:string){
  try{await navigator.clipboard.writeText(isin);copied.value=isin}
  catch(err){
    console.warn('[StockHeaderProducts] Failed to copy ISIN:',err)
    copied.value=''
  }
}
onBeforeUnmount(()=>controller.abort())
</script>
<template>
  <PopoverRoot @update:open="load">
    <PopoverTrigger class="flex items-center gap-2 rounded-full border-0 bg-hovered px-2 font-sans text-xs leading-5 text-ink">
      {{ symbol.split(':')[1] }} <span>{{ market }}</span><ChevronDown :size="14"/>
    </PopoverTrigger>
    <PopoverPortal>
      <PopoverContent aria-label="该证券的上市产品" align="start" :side-offset="6" :collision-padding="12"
        class="region-view z-[6300] max-h-[min(70dvh,440px)] w-[min(390px,92vw)] overflow-auto rounded-xl border border-solid border-subtle/20 bg-preview p-4 font-sans text-sm text-ink shadow-lg">
        <div class="mb-4 flex items-center justify-between">
          <strong>{{ exchange }} · {{ currency }}</strong>
          <PopoverClose aria-label="关闭上市产品" class="grid size-7 place-items-center rounded-lg border-0 bg-transparent text-ink hover:bg-hovered"><X :size="16"/></PopoverClose>
        </div>
        <div v-if="busy" role="status">加载中…</div>
        <div v-else-if="error" role="alert" class="text-subtle">{{ error }}</div>
        <div v-else-if="!rows.length">{{ symbol }} · 暂无其他上市资料</div>
        <div v-for="row in rows" :key="path(row)" class="flex items-center gap-2 border-0 border-b border-solid border-subtle/15 py-3">
          <RouterLink v-if="stockHeaderIdentity(path(row))" :to="path(row)"><span class="text-focus">{{ row.exchange }} {{ row.code }}</span></RouterLink>
          <span v-else>{{ row.exchange }} {{ row.code }}</span>
          <span class="text-xs text-subtle">{{ row.currency }}</span>
          <Primitive v-if="row.isin" as="button" :aria-label="'复制 ISIN '+row.isin" @click="copy(row.isin)" class="ml-auto flex items-center gap-1 border-0 bg-transparent text-subtle hover:text-ink">
            {{ row.isin }} <component :is="copied===row.isin?Check:Copy" :size="14"/>
          </Primitive>
        </div>
      </PopoverContent>
    </PopoverPortal>
  </PopoverRoot>
</template>

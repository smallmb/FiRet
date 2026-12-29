<script setup lang="ts">
import { computed,ref,watch } from 'vue'
import { requestRaw } from '../../../platform/http'
import { Primitive } from 'reka-ui'
import { ArrowDown, ArrowUp, ChevronsUpDown } from '@lucide/vue'
import { stockAmount, stockNumber } from '../../stocks/stock-page-model'
import MemberLink from './MemberLink.vue'
import { percent } from '../../market/site/market-site-api'

import { columns, sortedMembers, type Key, type Member } from './member-model'

// 按估值从高到低显示，切换排序从第一页开始。
const key=ref<Key>('market_cap')
const descending=ref(true)
function sort(field:Key){
  descending.value=field===key.value?!descending.value:field!=='symbol'
  key.value=field
  page.value=1
}
const props=defineProps<{members:Member[];stamp:string|null;compact:boolean}>()
const search=ref('')
const page=ref(1)
const filtered=computed(()=>sortedMembers(props.members,search.value,key.value,descending.value))
const size=computed(()=>props.compact?8:40)
const pageRows=computed(()=>filtered.value.slice((page.value-1)*size.value,page.value*size.value))
// 旧版服务只提供成分名单。按当前页批量读取已发布报价，关闭无法跨页排序的列。
const legacy=computed(()=>props.members.length>0&&!props.members.some(row=>'as_of' in row||'valuation_date' in row))
const quotes=ref(new Map<string,Member>())
const visible=computed(()=>pageRows.value.map(row=>({...row,...quotes.value.get(row.symbol)})))
const shownColumns=computed(()=>legacy.value?columns.filter(([id])=>['symbol','price','change_percent','volume','as_of'].includes(id)):columns)
watch([pageRows,legacy],async([rows,old],_,cleanup)=>{
  quotes.value=new Map()
  if(!old||!rows.length)return
  const controller=new AbortController()
  cleanup(()=>controller.abort())
  try{
    const {data}=await requestRaw<{data:{items:Member[]}}>({url:'/stocks/quotes',params:{symbols:rows.map(row=>row.symbol).join(',')},signal:controller.signal})
    if(!controller.signal.aborted)quotes.value=new Map(data.data.items.map(item=>[item.symbol,item]))
  }catch{ /* 行情缺失不应阻断名单与证券跳转。 */ }
},{immediate:true})
// 自动刷新同日名单时保留用户正在看的分页。
watch([search,()=>props.compact,()=>props.stamp],()=>page.value=1)
watch(()=>filtered.value.length,n=>{page.value=Math.min(page.value,Math.max(1,Math.ceil(n/size.value)))})
</script>
<template>
  <div v-if="members.length" class="min-w-0">
    <div class="flex flex-wrap items-center justify-between gap-4 pt-3 pb-5 text-sm">
      <div class="space-y-1">
        <p :class="compact?'text-sm':'text-base md:text-lg'">截至 {{ stamp }}，共 {{ members.length.toLocaleString() }} 只成分股</p>
        <p v-if="!legacy" class="text-sm text-subtle">
          {{ members.filter(row=>row.price!=null).length.toLocaleString() }} 只提供行情 · {{ members.filter(row=>row.market_cap!=null).length.toLocaleString() }} 只提供市值
          <span v-if="compact"> · 按可用总市值排序，非指数权重</span>
          <span v-else> · 各项数据以表中日期为准</span>
        </p>
      </div>
      <Primitive v-if="!compact" as="input" type="search" :value="search" @input="search=($event.target as HTMLInputElement).value"
        placeholder="搜索股票名称或代码" aria-label="搜索成分股" class="rounded-full border-0 bg-hovered px-4 py-3 font-sans text-ink"/>
    </div>
    <!-- 概览保留证券、价格和涨跌幅，更多指标由完整成分表承载。 -->
    <div v-if="compact&&!legacy" class="grid gap-x-12 lg:grid-cols-2">
      <div v-for="item in visible" :key="item.symbol"
        class="group detail-list-row flex min-w-0 flex-wrap items-center justify-between gap-2 py-4">
        <MemberLink :item="item"/>
        <div class="ml-auto flex items-center gap-3 text-right tabular-nums">
          <span class="text-ink">{{ stockNumber(item.price) }} <small v-if="item.price!=null" class="text-subtle">{{ item.currency }}</small></span>
          <span class="min-w-18" :class="!item.change_percent?'':item.change_percent>0?'text-fall':'text-rise'">{{ percent(item.change_percent) }}</span>
        </div>
      </div>
    </div>
    <div v-else class="overflow-x-auto">
      <table :class="legacy?'min-w-[620px]':'min-w-[1050px]'" class="w-full detail-data-table border-separate border-spacing-0 text-right text-sm whitespace-nowrap tabular-nums">
        <thead><tr class="border-0 border-b border-solid border-subtle/25">
          <th v-for="[id,label] in shownColumns" :key="id" :aria-sort="key!==id?'none':descending?'descending':'ascending'"
            class="first:sticky first:left-0 first:bg-surface first:text-left aria-[sort=ascending]:text-ink aria-[sort=descending]:text-ink">
            <span v-if="legacy&&id!=='symbol'" class="px-2 text-sm font-medium">{{ label }}</span>
            <Primitive v-else as="button" @click="sort(id)" class="inline-flex items-center gap-1 border-0 bg-transparent px-2 py-4 font-sans text-sm font-medium text-inherit hover:text-ink">
              {{ label }}<component :is="key!==id?ChevronsUpDown:descending?ArrowDown:ArrowUp" :size="14"/>
            </Primitive>
          </th>
        </tr></thead>
        <tbody>
          <tr v-for="item in visible" :key="item.symbol" class="group [&>*]:border-0 [&>*]:border-b [&>*]:border-solid [&>*]:border-subtle/15 [&_td]:px-2 [&_td]:py-2">
            <td class="sticky left-0 bg-surface text-left group-hover:bg-hovered group-focus-within:bg-hovered">
              <MemberLink :item="item"/>
            </td>
            <td v-if="!legacy">{{ stockAmount(item.market_cap) }} <small v-if="item.market_cap!=null">{{ item.valuation_currency }}</small></td>
            <td>{{ stockNumber(item.price) }} <small v-if="item.price!=null">{{ item.currency }}</small></td>
            <td :class="!item.change_percent?'':item.change_percent>0?'text-fall':'text-rise'">{{ percent(item.change_percent) }}</td>
            <td>{{ stockAmount(item.volume) }}</td><td v-if="!legacy">{{ stockNumber(item.pe_ttm) }}</td>
            <td v-if="!legacy">{{ item.dividend_yield_percent==null?'—':stockNumber(item.dividend_yield_percent)+'%' }}</td>
            <td class="text-sm">{{ item.as_of?.slice(0,10)||'—' }}</td>
            <td v-if="!legacy" class="text-sm">{{ item.valuation_date||'—' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="!visible.length">未找到匹配的成分股</p>
    <div v-if="!compact && filtered.length>size" class="mt-5 flex items-center justify-end gap-4">
      <Primitive as="button" :disabled="page<=1" @click="page--" class="rounded-lg border-0 bg-hovered p-3 text-ink disabled:opacity-40">上一页</Primitive>
      {{ page }} / {{ Math.ceil(filtered.length/size) }}
      <Primitive as="button" :disabled="page*size>=filtered.length" @click="page++" class="rounded-lg border-0 bg-hovered p-3 text-ink disabled:opacity-40">下一页</Primitive>
    </div>
  </div>
  <p v-else>暂无已核验的成分股名单</p>
</template>

<script setup lang="ts">
import StockSentiment from './StockSentiment.vue'
import DetailStories from '../instruments/detail/DetailStories.vue'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPageNews,type StockNewsPage } from './stock-page-api'
import NewsReaderDialog from '../news/NewsReaderDialog.vue'
import { Primitive } from 'reka-ui'
import type { ReaderNewsItem } from '../news/reader-types'
import { newsDate } from '../news/reader-model'
// 新闻分页与文章校验保留证券上下文，离开组件时取消未完成的请求。
const props=defineProps<{symbol:string;compact?:boolean}>(),route=useRoute(),router=useRouter()
const payload=ref<StockNewsPage>(),busy=ref(false),error=ref('')
const page=computed(()=>Math.max(1,Number(route.query.page)||1)),id=computed(()=>props.compact?'':String(route.query.article||''))
const stories=computed(()=>props.compact?payload.value?.items.slice(0,6):payload.value?.items)
const readerStories=computed<ReaderNewsItem[]>(()=>payload.value?.items.map(item=>({...item,headline_only:!item.summary}))||[])
let controller:AbortController|undefined,revision=0
async function load(){const seq=++revision;controller?.abort();const current=controller=new AbortController();busy.value=true;error.value='';try{const result=await getPageNews(props.symbol,page.value,current.signal);if(seq===revision)payload.value=result}catch(err){if(seq===revision&&!current.signal.aborted){console.warn('[StockNews] Failed to load stock news:',err);error.value='新闻暂不可用'}}finally{if(seq===revision)busy.value=false}}
function select(article:string) {
  void router.push({path:route.path,query:{...route.query,article},state:{newsReturn:route.path}})
}
watch([()=>props.symbol,page],load,{immediate:true})
onBeforeUnmount(()=>{revision++;controller?.abort()})
</script>
<template>
<DetailStories v-if="compact&&!error" :busy="busy" :more="`/symbols/${symbol.replace(':','-')}/news/`"
  :items="(stories||[]).map(item=>({...item,to:{path:`/symbols/${symbol.replace(':','-')}/news/`,query:{article:item.id}}}))"/>
<section v-else class="stock-news" :aria-busy="busy">
  <StockSentiment v-if="!compact" :symbol="symbol" />
  <header><h2>新闻</h2></header>
  <p v-if="error" class="stock-news-empty" role="alert">{{ error }} <Primitive as="button" @click="load">重试</Primitive></p>
  <p v-else-if="busy&&!payload" class="stock-news-empty">加载中…</p>
  <p v-else-if="!stories?.length" class="stock-news-empty">暂无相关新闻</p>
  <Primitive v-for="item in stories" :key="item.id" as="button" class="detail-list-row stock-news-row" @click="select(item.id)">
    <time>{{ newsDate(item.published_at,false,item.publication_precision==='date') }}</time>
    <span>{{ item.title }}</span><small>{{ item.publisher }}</small>
  </Primitive>
  <nav v-if="!compact && payload && (page>1 || payload.has_more)" class="stock-news-pages" aria-label="新闻分页">
    <Primitive as="button" :disabled="page<=1" @click="router.replace({query:{...route.query,page:page-1}})">上一页</Primitive>
    <span>{{ page }}</span>
    <Primitive as="button" :disabled="!payload.has_more" @click="router.replace({query:{...route.query,page:page+1}})">下一页</Primitive>
  </nav>
  <NewsReaderDialog v-if="id" :id="id" :items="readerStories" :symbol="symbol"/>
</section>
</template>
<style scoped>
header{display:flex;align-items:center;gap:16px;margin-bottom:24px}h2{margin:0 auto 0 0;font-size:28px;line-height:36px;font-weight:600}a{color:inherit;text-decoration:none;font-size:14px}button{color:inherit;cursor:pointer}header button,.stock-news-pages button,.stock-news-empty button{padding:6px 12px;border:1px solid #787b8640;border-radius:6px;background:transparent;font-size:14px}.stock-news-row{display:grid;grid-template-columns:120px 1fr 140px;gap:24px;align-items:center;width:100%;padding:20px 0;border:0;border-bottom:1px solid #787b8630;background:none;text-align:left}.stock-news-row>span{font-size:16px;line-height:24px}.stock-news-row time,.stock-news-row small{font-size:12px;line-height:18px;color:var(--color-text-secondary)}.stock-news-empty{padding:32px 0;font-size:14px;color:var(--color-text-secondary)}.stock-news-pages{display:flex;justify-content:center;align-items:center;gap:16px;margin-top:24px}.stock-news-pages button:disabled{opacity:.4;cursor:default}button:focus-visible,a:focus-visible{outline:2px solid #2962ff;outline-offset:-2px}@media(max-width:700px){.stock-news-row{grid-template-columns:1fr;gap:8px}.stock-news-row small{display:none}h2{font-size:24px;line-height:32px}}
</style>

<script setup lang="ts">

import { ArrowUpRight, ChevronRight } from '@lucide/vue'
import { computed,onMounted,ref,watch } from 'vue'
import { Primitive } from 'reka-ui'
import StockAvatar from '../market/region/StockAvatar.vue'
import { getPageQuote, getPageBars } from '../stocks/stock-page-api'
import type { ReaderNewsItem } from './reader-types'
import { isDomesticNewsSymbol,newsDate,readerArticle,safeNewsUrl,headlineSymbols,newsParagraphs } from './reader-model'
import ArticleSegments from './ArticleSegments.vue'
import NewsRelatedChart from './NewsRelatedChart.vue'
import NewsIcon from './NewsIcon.vue'
import providers from './filter-options.json'
const props=defineProps<{item:ReaderNewsItem;fullscreen?:boolean;related?:ReaderNewsItem[];latest?:ReaderNewsItem[]}>()
defineEmits<{symbol:[code:string];select:[id:string];copy:[]}>()
const article=computed(()=>readerArticle(props.item)),heading=ref<HTMLElement>()
const provider=computed(()=>providers.source.find(row=>row.label===props.item.publisher))
const providerPath=computed(()=>`/news/top-providers/${encodeURIComponent(provider.value?.value || props.item.publisher)}`)
const providerFlow=computed(()=>`/news-flow/?source=${encodeURIComponent(provider.value?.value||props.item.publisher)}`)
const logos:Record<string,[string,string]>={Reuters:['/assets/news-reuters-light.svg','/assets/news-reuters-dark.svg'],Gelonghui:['/assets/news-gelonghui-light.svg','/assets/news-gelonghui-dark.svg'],BusinessWire:['/assets/news-businesswire-light.svg','/assets/news-businesswire-dark.svg']}
// 标识按来源别名匹配，筛选和归属仍使用数据库原名。
const brand=computed(()=>{
  const name = props.item.publisher.trim()
  if (/^(格隆汇|gelonghui)/i.test(name)) return logos.Gelonghui
  if (/^(路透|reuters)/i.test(name)) return logos.Reuters
  if (/^business\s*wire/i.test(name)) return logos.BusinessWire
  return undefined
})
const published = computed(()=>{
  const date = props.item.published_at
  if (!date || !Number.isFinite(Date.parse(date))) return '发布时间未知'
  const stamp = new Date(date)
  const day = stamp.toLocaleDateString('zh-CN',{timeZone:'Asia/Shanghai',dateStyle:'long'})
  if (props.item.publication_precision==='date') return day
  return day+' GMT+8 '+stamp.toLocaleTimeString('zh-CN',{timeZone:'Asia/Shanghai',hour:'2-digit',minute:'2-digit',hourCycle:'h23'})
})
// 保持原有顺序，侧栏采用首个可查看行情的国内证券。
const chartSymbol = computed(() => props.item.symbols.find(s => isDomesticNewsSymbol(s.code)))
const subjects = computed(()=>headlineSymbols(props.item))
const changes = ref<Record<string,number>>({})
watch(()=>props.item, (_,__,cleanup)=>{
  const controller = new AbortController()
  cleanup(()=>controller.abort())
  changes.value={}
  // 仅订阅当前新闻的主要证券，保留延时发布口径，关闭或翻篇就取消。
  const {signal} = controller
  const codes = subjects.value.slice(0,4).map(s=>s.code).filter(code=>/^(?:SSE|BSE|SZSE|HKEX):\d+$/.test(code))
  async function quote(code:string,subscribe:boolean) {
    try {
      const {data}=await getPageQuote(code,signal)
      if (signal.aborted || data?.profile.symbol!==code) return
      const pct=data.quote.change_percent
      if(pct!=null && Number.isFinite(pct)) changes.value[code]=pct
      else if(subscribe && data.quote.market_status==='open') {
        await getPageBars(code,'1m','none',signal,true,true)
      }
    } catch { /* 行情失败不影响阅读。 */ }
  }
  for(const code of codes) void quote(code,!!props.fullscreen)
  const refresh = window.setInterval(()=>{
    if (!document.hidden) for(const code of codes) void quote(code,false)
  },30000)
  cleanup(()=>clearInterval(refresh))
},{immediate:true})
onMounted(()=>heading.value?.focus({preventScroll:true}))
</script>
<template>
  <!-- 正文、侧栏和来源推荐均由新闻数据驱动，保留原来的信息区域和访问边界。 -->
  <article class="native-news-article nf-article" :class="{'text-subtle!':fullscreen,'article-restricted':item.article_access==='restricted'}">
    <nav v-if="fullscreen" class="article-breadcrumbs" aria-label="新闻路径">
      <RouterLink to="/news">新闻</RouterLink><span>/</span>
      <RouterLink :to="providerPath">{{ item.publisher }}</RouterLink><span>/</span>
      <span class="article-crumb-title">{{ item.title }}</span>
    </nav>
    <RouterLink :to="providerPath" class="article-provider">
      <template v-if="brand">
        <img :src="brand[0]" :alt="item.publisher" width="120" height="28" class="provider-logo-light">
        <img :src="brand[1]" :alt="item.publisher" width="120" height="28" class="provider-logo-dark">
      </template>
      <strong v-else>{{ item.publisher }}</strong>
    </RouterLink>
    <h2 ref="heading" data-qa-id="news-description-title" tabindex="-1"
      :class="{'text-[30px]! leading-9! md:text-[48px]! md:leading-[56px]!':fullscreen}">{{ item.title }}</h2>
    <div class="article-meta">
      <time :datetime="item.published_at||undefined">{{ published }}</time>
      <Primitive as="button" aria-label="复制新闻链接" class="hover:bg-hovered!" @click="$emit('copy')"><NewsIcon name="link"/></Primitive>
    </div>
    <div class="article-layout">
      <main class="article-main">
        <div v-if="subjects.length" class="article-symbols">
          <Primitive :data-cursor-hint="s.name" :aria-description="s.name" v-for="s in subjects" :key="s.code" :aria-label="s.name" as="button" @click="$emit('symbol',s.code)"
            class="inline-flex items-center gap-1.5 hover:brightness-125">
            <StockAvatar :symbol="s.code" :name="s.name" :src="s.logo_url" class="grid size-[18px] place-items-center bg-surface text-xs"/>
            {{ s.code.startsWith('HKEX:') ? Number(s.code.split(':')[1]) : s.code.split(':')[1] }}
            <span v-if="changes[s.code]!=null" :class="changes[s.code]!>0?'text-fall!':changes[s.code]!<0?'text-rise!':''">
              {{ changes[s.code]!>0?'+':'' }}{{ changes[s.code]!.toFixed(2) }}%
            </span>
            <span v-else>{{ s.name }}</span>
          </Primitive>
        </div>
        <section v-if="item.article_access==='restricted'" class="article-access"><h3>阅读全文</h3><p>请前往来源阅读全文。</p><a v-if="safeNewsUrl(item.url)" :href="safeNewsUrl(item.url)" target="_blank" rel="noopener noreferrer">前往来源查看 <ArrowUpRight class="inline-block align-middle" :size="16" aria-hidden="true" /></a></section>
        <div v-else class="article-body"><template v-if="article"><template v-for="(paragraph,i) in article.paragraphs" :key="i"><ul v-if="paragraph.type==='ul'"><li v-for="(row,j) in paragraph.items" :key="j"><ArticleSegments :segments="row.segments" :symbols="item.symbols" @symbol="$emit('symbol',$event)"/></li></ul><p v-else><ArticleSegments :segments="paragraph.segments||[]" :symbols="item.symbols" @symbol="$emit('symbol',$event)"/></p></template></template><section v-else-if="item.summary && item.summary.trim() !== item.title.trim()"><p v-for="(text,i) in newsParagraphs(item.summary)" :key="i">{{ text }}</p></section><section v-else-if="!item.summary" class="article-muted"><h3>{{ item.headline_only?'此新闻仅提供标题':'正文尚未收录' }}</h3></section></div>
        <nav class="article-tags" aria-label="新闻标签"><RouterLink :to="providerPath">{{ item.publisher }}</RouterLink><RouterLink v-if="subjects.some(s=>/^(SSE|SZSE|BSE):/.test(s.code))" to="/news/markets/stocks/">中国股票</RouterLink>
          <RouterLink v-if="subjects.some(s=>s.code.startsWith('HKEX:')) || item.market==='hk'" to="/news-flow/?country=hk">中国香港股票</RouterLink>
        </nav>
        <section v-if="item.duplicate_sources?.length" class="article-dup-sources" aria-label="同题其他来源">
          <h4>同题其他来源（{{ item.duplicate_sources.length }} 家）</h4>
          <ul>
            <li v-for="(dup, idx) in item.duplicate_sources" :key="dup.url || `${dup.source}-${idx}`">
              <a v-if="safeNewsUrl(dup.url)" :href="safeNewsUrl(dup.url)" target="_blank" rel="noopener noreferrer">
                <span>{{ dup.source }}</span>
                <small v-if="dup.published_at">{{ newsDate(dup.published_at, true, false) }}</small>
                <ArrowUpRight :size="13" aria-hidden="true" />
              </a>
              <span v-else>{{ dup.source }}<small v-if="dup.published_at"> · {{ newsDate(dup.published_at, true, false) }}</small></span>
            </li>
          </ul>
        </section>
        <p v-if="article?.copyright" class="article-copyright">{{ article.copyright }}</p><p v-if="article?.is_summary" class="article-copyright">摘要</p>
        <a v-if="safeNewsUrl(item.url)&&article?.show_source_link!==false" class="article-source w-fit items-center gap-2 hover:bg-hovered" :href="safeNewsUrl(item.url)" target="_blank" rel="noopener noreferrer">阅读更多来自{{ item.publisher }} <ArrowUpRight class="inline-block align-middle" :size="16" aria-hidden="true" /></a>
      </main>
      <aside v-if="!fullscreen" class="article-sidebar" aria-label="文章相关信息"><NewsRelatedChart v-if="chartSymbol" :symbol="chartSymbol"/><section class="article-latest"><h3><RouterLink to="/news-flow/">最新消息 <ChevronRight class="inline-block align-middle" :size="16" aria-hidden="true" /></RouterLink></h3><div class="article-story-list"><button class="hover-row" v-for="story in (latest||[]).filter(s=>s.id!==item.id).slice(0,15)" :key="story.id" @click="$emit('select',story.id)"><small>{{ story.publisher }}</small><span>{{ story.title }}</span></button><p v-if="!latest?.length" class="article-muted">暂无其他新闻</p></div></section></aside>
      <footer v-if="!fullscreen" class="article-related"><h3><RouterLink :to="providerFlow">来自{{ item.publisher }}的更多新闻 <ChevronRight class="inline-block align-middle" :size="16" aria-hidden="true" /></RouterLink></h3><div class="article-story-list"><button class="hover-row" v-for="story in related||[]" :key="story.id" @click="$emit('select',story.id)"><small>{{ newsDate(story.published_at,false,story.publication_precision==='date') }}</small><span>{{ story.title }}</span></button><p v-if="!related?.length" class="article-muted">暂无该来源的其他新闻</p></div></footer>
    </div>
  </article>
</template>
<style scoped>
.native-news-article{width:calc(100% - 64px);max-width:680px;margin:0 auto;padding:4px 0 48px;color:var(--color-text-primary);font-family:inherit}.article-breadcrumbs{display:flex;gap:10px;align-items:center;white-space:nowrap;overflow:hidden;margin-bottom:48px;color:var(--color-text-secondary);font-size:13px;line-height:18px}.article-breadcrumbs a{flex-shrink:0}.article-crumb-title{overflow:hidden;text-overflow:ellipsis}a{color:inherit;text-decoration:none}.article-provider{display:flex;align-items:center;min-height:28px;font-size:18px;line-height:24px;font-weight:600;margin-bottom:24px}.article-provider img{width:120px;height:28px;object-fit:contain;object-position:left center}.provider-logo-dark{display:none}:global([data-theme=dark] .provider-logo-light){display:none}:global([data-theme=dark] .provider-logo-dark){display:block}h2{font-family:inherit;font-size:24px;line-height:30px;font-weight:600;margin:0 0 24px;overflow-wrap:anywhere}h2:focus{outline:none}.article-meta{display:flex;gap:16px;align-items:center;justify-content:space-between;margin-bottom:30px}.article-meta time,.article-muted{font-size:13px;line-height:18px;color:var(--color-text-secondary)}.article-meta button{display:grid;place-items:center;width:34px;height:34px;border:1px solid #787b8640;border-radius:8px;background:none;color:inherit;cursor:pointer}.article-layout{display:grid;grid-template-columns:minmax(0,1fr);gap:32px}.article-main,.article-sidebar,.article-related{min-width:0}.article-symbols,.article-tags{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 24px}.article-symbols button,.article-tags a{padding:6px 10px;border:1px solid #787b8640;border-radius:6px;background:transparent;color:inherit;font-family:inherit;font-weight:600;font-size:14px;line-height:20px;cursor:pointer}.article-symbols span{font-weight:400;color:var(--color-text-secondary)}.article-tags{margin-top:24px}.article-tags a{font-weight:400;font-size:12px}.article-symbols button{background:var(--region-hover);border:0;border-radius:20px}.article-body{font-size:18px;line-height:28px;overflow-wrap:anywhere;white-space:pre-line}.article-body p{margin:0 0 24px}.article-body ul{padding-left:24px}.article-body li{margin-bottom:12px}.article-copyright{font-size:14px;line-height:22px;color:var(--color-text-secondary);margin:24px 0}
.article-dup-sources{margin:24px 0;padding:14px 16px;border:1px solid #787b8630;border-radius:10px;background:color-mix(in srgb,var(--color-text-primary) 3%,transparent)}
.article-dup-sources h4{margin:0 0 10px;font-size:13px;font-weight:600;color:var(--color-text-secondary)}
.article-dup-sources ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:8px}
.article-dup-sources li a,.article-dup-sources li>span{display:inline-flex;align-items:center;gap:6px;padding:5px 10px;border-radius:8px;border:1px solid #787b8635;font-size:12.5px;color:inherit}
.article-dup-sources li a:hover{background:var(--control-hover,#f0f0f0);color:#2962ff}
.article-dup-sources li small{color:var(--color-text-secondary);font-size:11.5px}.article-source{display:flex;justify-content:center;border:1px solid #787b8650;border-radius:8px;padding:12px 16px;margin:32px 0;font-size:16px;line-height:24px;font-weight:500}h3{font-size:20px;line-height:28px;font-weight:600;margin:0 0 20px}.article-sidebar{display:flex;flex-direction:column;gap:40px}.article-related{border-top:1px solid #787b8640;padding-top:28px}.article-story-list button{display:flex;flex-direction:column;gap:6px;text-align:left;width:100%;padding:16px 0;border:0;border-bottom:1px solid #787b8620;background:transparent;color:inherit;font-family:inherit;font-weight:500;font-size:16px;line-height:24px;cursor:pointer}.article-story-list small{font-size:12px;font-weight:400;line-height:18px;color:var(--color-text-secondary)}.article-access{padding:24px;border:1px solid #787b8640;border-radius:12px}.article-access a{color:#2962ff}button:focus-visible,a:focus-visible{outline:2px solid #2962ff;outline-offset:2px}@container nf-reader (min-width:1188px){.native-news-article{max-width:1124px}.article-layout{grid-template-columns:680px 380px;column-gap:64px;row-gap:32px}.article-main{grid-column:1;grid-row:1}.article-sidebar{grid-column:2;grid-row:1/span 2}.article-related{grid-column:1;grid-row:2}}@container nf-reader (max-width:820px){h2{font-size:24px;line-height:30px}.article-body{font-size:18px;line-height:28px}}@media(max-width:767px){.native-news-article{width:calc(100% - 40px)}h2{font-size:24px;line-height:30px}.article-body{font-size:18px;line-height:28px}}
</style>

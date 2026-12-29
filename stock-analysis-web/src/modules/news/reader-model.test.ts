import { collapseDuplicateNews } from './duplicate-stories'
import { expect,it } from 'vitest'
import { headlineSymbols,newsParagraphs,matchesNews,readerArticle,safeNewsUrl,type NewsFilters } from './reader-model'
import type { ReaderNewsItem } from './reader-types'
const item:ReaderNewsItem={id:'article-1',title:'公司发布季度业绩',summary:'营业收入增长',published_at:'2026-12-02T12:00:00+08:00',publisher:'财经',headline_only:false,country:'cn',symbols:[{code:'SSE:600036',name:'招商银行'}]}
const filters:NewsFilters={watchlist:[],symbol:[],market:[],activity:[],country:[],source:[]}

it('筛选条件组合使用原始证券与新闻分类，收藏只匹配对应证券',()=>{
  expect(matchesNews(item,{...filters,activity:['financial_statement'],country:['g20']},[],name=>name)).toBe(true)
  expect(matchesNews(item,{...filters,watchlist:['favorites']},['SZSE:300750'],name=>name)).toBe(false)
  expect(matchesNews(item,{...filters,watchlist:['favorites'],symbol:['SSE:600036']},['SSE:600036'],name=>name)).toBe(true)
})
it('正文拒绝执行型链接和不属于文章的证券，纯文本保留为数据',()=>{
  expect(safeNewsUrl('javascript:alert(1)')).toBeUndefined()
  const raw={source_url:'https://example.com/news',captured_at:'2026-12-02T12:00:00Z',paragraphs:[{segments:[{text:'<script>文本</script>',href:'https://example.com'}]}]}
  expect(readerArticle({...item,article:raw as unknown as ReaderNewsItem['article']})?.paragraphs[0]?.segments?.[0]?.text).toBe('<script>文本</script>')
  expect(readerArticle({...item,article:{...raw,paragraphs:[{segments:[{symbol:'SZSE:300750'}]}]} as unknown as ReaderNewsItem['article']})).toBeUndefined()
})

it('同题合并不会把另一来源的正文或摘要挂在首篇名下',()=>{
  const primary = {...item,title:'某公司发布最新季度业绩预告并披露具体增长金额'}
  const duplicate = {...primary,id:'rss-2',publisher:'别家媒体',summary:'另一来源提供了更长的详细内容'}
  const rows = collapseDuplicateNews([primary,duplicate])
  expect(rows).toHaveLength(1)
  expect(rows[0]?.summary).toEqual(primary.summary)
})

it('保留英文与数字内部空格，按句间空白还原快讯段落',()=>{
  expect(newsParagraphs('收益 2.50 CNY。 第二段。')).toEqual(['收益 2.50 CNY。','第二段。'])
  expect(headlineSymbols({...item,title:'阅文盘中上涨',symbols:[{code:'HKEX:00772',name:'阅文集团'},...item.symbols]}).map(s=>s.code)).toEqual(['HKEX:00772'])
})

import {expect,it} from 'vitest'
import {stockHeaderTabs,stockHeaderIdentity,classificationLink,headerTime} from './header-model'
// 验证公司股票复用与指数隔离，以及历史共用模板地址的真实ID。
it('按三只股票各自ID解析，排除指数和宏观',()=>{for(const slug of ['SZSE-002594','SSE-600036','HKEX-00700'])expect(stockHeaderIdentity(`/symbols/${slug}/`)?.symbol).toBe(slug.replace('-',':'));expect(stockHeaderIdentity('/symbols/SSE-000001/')).toBeUndefined();expect(stockHeaderIdentity('/symbols/SZSE-399106/')).toBeUndefined();expect(stockHeaderIdentity('/symbols/SZSE-002594/',{view:'index'})).toBeUndefined();expect(stockHeaderIdentity('/symbols/SZSE-002594/news/',{stock_symbol:'HKEX-700'})).toEqual({symbol:'HKEX:00700',slug:'HKEX-00700',tab:'news'})})
it('分类与报价时间保留本地口径，空值不生成伪时间',()=>{expect(classificationLink('industry','制造业','电子设备','SZSE')).toContain('industry_id=%E5%88%B6%E9%80%A0%E4%B8%9A%3A%3A%E7%94%B5%E5%AD%90%E8%AE%BE%E5%A4%87');expect(classificationLink('sector',null,null,'HKEX')).toBeUndefined();expect(headerTime(null)).toBe('');expect(headerTime('2026-12-01T14:20:00+08:00')).toBe('在GMT+8 14:20')})

it('股票详情只开放七个业务页签，旧观点链接不再进入股票详情',()=>{
  expect(stockHeaderTabs.map(([,label])=>label)).toEqual(['概览','财务','申报文件','新闻','技术指标','预测','季节性'])
  expect(stockHeaderIdentity('/symbols/SSE-603993/ideas/')).toBeUndefined()
})

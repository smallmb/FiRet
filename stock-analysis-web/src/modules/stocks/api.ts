import { requestData } from '../../platform/http'
import { mockData } from '../../mocks/demo-data'
import type { AnalysisJob } from './analysis-types'
import type { ApiResponse } from '../../platform/api-types'
import type { StockBarsResult, StockDetail, StockNewsItem, StockNewsResult, StockSentiment, SentimentTrendPoint, TechnicalIndicators, TechnicalRating } from './types'

export function getStock(code: string): Promise<ApiResponse<StockDetail>> {
  return requestData({ method: 'GET', url: `/stocks/${encodeURIComponent(code)}` }, () => mockData.stock(code))
}

export function getStockBars(
  code: string,
  interval = '1D',
  adjust: 'none' | 'qfq' | 'hfq' = 'none',
  range?: string,
): Promise<ApiResponse<StockBarsResult>> {
  return requestData({
    method: 'GET',
    url: `/stocks/${encodeURIComponent(code)}/bars`,
    params: { interval, adjust, range },
  }, () => mockData.bars(code, interval))
}

export function getTechnicalRating(code: string, period = '1D'): Promise<ApiResponse<TechnicalRating>> {
  return requestData({
    method: 'GET',
    url: `/stocks/${encodeURIComponent(code)}/technical-rating`,
    params: { interval: period },
  }, () => mockData.technicalRating(period))
}

export function getTechnicalIndicators(code: string, period = '1D'): Promise<ApiResponse<TechnicalIndicators>> {
  return requestData({
    method: 'GET',
    url: `/stocks/${encodeURIComponent(code)}/indicators`,
    params: { interval: period },
  }, () => mockData.indicators(period))
}

export function getStockNews(code: string, page = 1, pageSize = 20): Promise<ApiResponse<StockNewsResult>> {
  return requestData({
    method: 'GET',
    url: `/stocks/${encodeURIComponent(code)}/news`,
    params: { page, page_size: pageSize },
  }, mockData.news, (body: StockNewsResult) => body)
}

// 深链接单独向后端校验证券和文章关系，支持从任意页刷新打开。
export function getStockArticle(code: string, id: string) {
  return requestData<StockNewsItem, { item: StockNewsItem }>({
    method: 'GET', url: `/stocks/${encodeURIComponent(code)}/news/${encodeURIComponent(id)}`,
  }, () => ({ data: null, status: 'empty' }), body => body.item)
}

export function getStockSentiment(code: string): Promise<ApiResponse<StockSentiment>> {
  return requestData({ method: 'GET', url: `/stocks/${encodeURIComponent(code)}/sentiment` }, mockData.sentiment)
}

export function getStockSentimentTrend(code: string): Promise<ApiResponse<SentimentTrendPoint[]>> {
  return requestData({ method: 'GET', url: `/stocks/${encodeURIComponent(code)}/sentiment-trend` }, mockData.sentimentTrend)
}

export function createStockAnalysis(code: string): Promise<ApiResponse<AnalysisJob>> {
  const jobId = `demo-${encodeURIComponent(code)}-${Date.now()}`
  return requestData({ method: 'POST', url: `/stocks/${encodeURIComponent(code)}/analysis` }, () => mockData.analysisJob(jobId, code))
}

export function getAnalysisJob(jobId: string): Promise<ApiResponse<AnalysisJob>> {
  const encodedCode = jobId.split('-')[1] ?? ''
  const code = decodeURIComponent(encodedCode)
  return requestData({ method: 'GET', url: `/analysis/${encodeURIComponent(jobId)}` }, () => mockData.analysisJob(jobId, code))
}

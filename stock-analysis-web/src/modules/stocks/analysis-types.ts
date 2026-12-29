import type { StockNewsItem } from './types'

export type AnalysisJobStatus = 'pending' | 'running' | 'completed' | 'failed'

export interface AnalysisEvidence {
  technical_indicators: string[]
  news: StockNewsItem[]
  data_as_of: string | null
  model_version: string | null
  generated_at: string | null
}

export interface AnalysisSection {
  title: string
  content: string
  evidence_ids: string[]
}

export interface AnalysisReport {
  job_id: string
  status: AnalysisJobStatus
  stock_code: string
  model_version: string
  generated_at: string
  sections: AnalysisSection[]
  evidence: AnalysisEvidence
}

export interface AnalysisJob {
  job_id: string
  status: AnalysisJobStatus
  stock_code: string
  progress: number | null
  report: AnalysisReport | null
  error: string | null
}

export type ApiStatus =
  | 'success'
  | 'loading'
  | 'updating'
  | 'empty'
  | 'stale'
  | 'expired'
  | 'insufficient'
  | 'pending'
  | 'running'
  | 'completed'
  | 'failed'

export type ApiSource = 'mock' | 'backend'
export type ApiDataMode = 'live' | 'stale_cache' | 'local_fallback'

export interface ApiError {
  code: string
  message: string
  details?: unknown
}

export interface ApiResponse<T> {
  data: T | null
  status: ApiStatus
  source: ApiSource
  as_of: string | null
  updated_at: string
  error: ApiError | null
  data_mode?: ApiDataMode
  provider?: string
  source_api?: string
  fetched_at?: string
  warning?: string | null
}

export interface MockResult<T> {
  data: T | null
  status: ApiStatus
  as_of?: string | null
  error?: ApiError | null
}

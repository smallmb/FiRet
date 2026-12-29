export interface CollectorQueueStatus {
  configured: boolean
  tasks?: Record<string, number>
  ready_tasks?: number
  expired_leases?: number
  last_success_at?: string | null
}

export interface CollectorHealth {
  observed_at: string
  window_hours: number
  runs: Array<{
    family: string
    status: string
    runs: number
    reported_rows: number
    last_completed_at: string | null
  }>
  fundamentals_queue: CollectorQueueStatus
  technical_queue: CollectorQueueStatus
  note: string
}

export async function getCollectorHealth(hours = 24, signal?: AbortSignal): Promise<CollectorHealth> {
  if (!Number.isInteger(hours) || hours < 1 || hours > 168) {
    throw new RangeError('hours must be an integer between 1 and 168')
  }
  const base = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
  const response = await fetch(base + '/collectors/health?hours=' + hours, {
    signal, headers: { Accept: 'application/json' },
  })
  if (!response.ok) throw new Error('Collector health request failed: ' + response.status)
  return response.json() as Promise<CollectorHealth>
}

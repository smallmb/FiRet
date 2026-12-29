import { describe, expect, it } from 'vitest'
import { createStockAnalysis, getAnalysisJob, getStock, getStockBars } from './index'

describe('统一数据服务', () => {
  it('Mock 个股响应包含来源和时间元数据', async () => {
    const response = await getStock('002594')

    expect(response.source).toBe('mock')
    expect(response.status).toBe('success')
    expect(response.as_of).toBeTruthy()
    expect(response.updated_at).toBeTruthy()
    expect(response.data?.profile.name).toBe('比亚迪')
  })

  it('缺少历史 K 线时返回数据不足状态', async () => {
    const response = await getStockBars('002594')

    expect(response.source).toBe('mock')
    expect(response.status).toBe('insufficient')
    expect(response.data?.bars).toEqual([])
  })

  it('演示分析任务保持待处理且不会伪装成完成', async () => {
    const created = await createStockAnalysis('002594')
    const jobId = created.data?.job_id

    expect(created.status).toBe('pending')
    expect(created.data?.status).toBe('pending')
    expect(jobId).toBeTruthy()

    const current = await getAnalysisJob(jobId ?? '')
    expect(current.data?.status).toBe('pending')
    expect(current.data?.report).toBeNull()
  })
})

import axios, { type AxiosRequestConfig } from 'axios'
import type { ApiResponse, MockResult } from './api-types'

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || '/api/v1'
const dataMode = import.meta.env.VITE_DATA_MODE || (import.meta.env.MODE === 'test' ? 'mock' : 'backend')

const httpClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 15_000,
  headers: { 'Content-Type': 'application/json' },
})

// 迁移适配器保留旧接口的完整响应体、状态码和响应头，仍共用同一 Axios 客户端。
export function requestRaw<T>(config: AxiosRequestConfig) {
  return httpClient.request<T>(config)
}

function toResponse<T>(mockResult: MockResult<T>): ApiResponse<T> {
  return {
    data: mockResult.data,
    status: mockResult.status,
    source: 'mock',
    as_of: mockResult.as_of ?? null,
    updated_at: new Date().toISOString(),
    error: mockResult.error ?? null,
  }
}

export async function requestData<T, Raw = T>(
  config: AxiosRequestConfig,
  mockFactory: () => MockResult<T> | Promise<MockResult<T>>,
  unpack?: (body: Raw) => T,
): Promise<ApiResponse<T>> {
  if (dataMode === 'mock') return toResponse(await mockFactory())

  try {
    // 业务接口可直接返回分页对象或文章，统一在服务层转换为前端响应。
    if (unpack) {
      const response = await httpClient.request<Raw>(config)
      return { data: unpack(response.data), status: 'success', source: 'backend', as_of: null,
        updated_at: new Date().toISOString(), error: null }
    }
    const response = await httpClient.request<ApiResponse<T>>(config)
    return { ...response.data, source: 'backend' }
  } catch (error) {
    const message = axios.isAxiosError(error) ? error.message : '请求失败'
    const code = axios.isAxiosError(error) ? String(error.response?.status ?? error.code ?? 'API_ERROR') : 'UNKNOWN_ERROR'
    return {
      data: null,
      status: 'failed',
      source: 'backend',
      as_of: null,
      updated_at: new Date().toISOString(),
      error: { code, message },
    }
  }
}

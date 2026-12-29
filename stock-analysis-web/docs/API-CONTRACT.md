# 前端与 FastAPI 数据协议

本协议供前端与后续 FastAPI 服务联调。当前默认使用 `VITE_DATA_MODE=mock`；Mock 入口集中在 `src/mocks/`，页面组件不得直接读取快照文件或硬编码业务数据。切换为 `VITE_DATA_MODE=api` 后，服务层访问 `VITE_API_BASE_URL` 下的同名路径。

## 统一响应结构

```json
{
  "data": {},
  "status": "success",
  "source": "backend",
  "as_of": "2026-11-02T07:00:00+08:00",
  "updated_at": "2026-11-02T07:01:00+08:00",
  "error": null
}
```

`source` 为 `mock` 或 `backend`。`as_of` 是业务数据截至时间；未知时为 `null`。`updated_at` 是服务更新时间。`status` 支持 `success`、`loading`、`updating`、`empty`、`stale`、`expired`、`insufficient`、`pending`、`running`、`completed`、`failed`。失败时 `error` 为 `{ "code": "...", "message": "...", "details": ... }`；成功或无错误时为 `null`。

## 接口清单

| 方法 | 路径 | 前端类型 |
|---|---|---|
| GET | `/market/overview` | `MarketOverview` |
| GET | `/market/movers` | `MarketMovers` |
| GET | `/stocks` | `StockListResult` |
| GET | `/stocks/{code}` | `StockDetail` |
| GET | `/stocks/{code}/bars` | `StockBarsResult` |
| GET | `/stocks/{code}/technical-rating` | `TechnicalRating` |
| GET | `/stocks/{code}/indicators` | `TechnicalIndicators` |
| GET | `/stocks/{code}/news` | `StockNewsResult` |
| GET | `/stocks/{code}/sentiment` | `StockSentiment` |
| GET | `/stocks/{code}/sentiment-trend` | `SentimentTrendPoint[]` |
| POST | `/stocks/{code}/analysis` | `AnalysisJob` |
| GET | `/analysis/{job_id}` | `AnalysisJob` |

请求参数：`/stocks` 支持市场、行业、搜索词、排序字段、排序方向、页码和每页数量；`bars` 支持 `interval`、起止时间与数量；技术评级和指标支持 `period`；新闻支持页码、数量、关键词和情绪筛选。

## 分析任务

`POST /stocks/{code}/analysis` 只创建分析任务，响应先返回 `pending` 或 `running`。前端通过 `GET /analysis/{job_id}` 轮询，直到 `completed` 或 `failed`。报告完成时须提供模型版本、生成时间、数据截至时间、技术指标结果、新闻证据及其引用关系。演示 Mock 只返回 `pending`，不模拟真实模型已完成分析。

## 前端服务入口

页面后续通过 `src/services/` 的函数访问数据，例如 `getMarketOverview()`、`getStock(code)`、`getStockBars(code)`、`createStockAnalysis(code)` 和 `getAnalysisJob(jobId)`。返回值始终符合统一响应结构。

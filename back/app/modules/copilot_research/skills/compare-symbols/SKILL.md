---
name: compare-symbols
description: 当用户需要按统一口径比较证券表现时使用。
metadata:
  agent: quant
---
# 比较标的

## 工作流程

1. 确认待比较的证券代码，必要时调用 search_instruments。
2. 使用一致时间范围和复权口径调用 price_history，核对币种。按需调用 company_financials。
3. 比较收益、波动与估值，用表格呈现结果并说明口径差异。

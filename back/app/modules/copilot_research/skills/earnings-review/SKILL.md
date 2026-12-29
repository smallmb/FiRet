---
name: earnings-review
description: 当用户需要核对财报数据和披露时间时使用。
metadata:
  agent: equity
---
# 财报回顾

## 工作流程

1. 调用 company_financials，核对报告期、披露日、币种和单位。
2. 比较可比期间的营收、利润与现金流，区分已披露数据和市场预期。
3. 需要价格反应时调用 price_history，注明事件窗口。按报告期说明主要变化。

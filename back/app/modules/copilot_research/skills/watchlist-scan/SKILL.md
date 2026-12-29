---
name: watchlist-scan
description: 当用户需要比较自选标的的趋势与形态时使用。
metadata:
  agent: quant
---
# 监视列表扫描

## 工作流程

1. 确认用户指定的自选标的范围。没有可用列表时请用户提供代码。
2. 对各标的调用 price_history、technical_indicators，按一致周期比较突破、回调和区间变化。
3. 最多列出五个候选，说明筛选依据和失效条件。

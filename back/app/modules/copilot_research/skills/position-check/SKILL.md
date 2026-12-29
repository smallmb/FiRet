---
name: position-check
description: 当用户需要检查持仓假设和止损距离时使用。
metadata:
  agent: risk
---
# 持仓检查

## 工作流程

1. 获取用户给出的方向、入场价、仓位和止损价。
2. 调用 price_history、technical_indicators 核对波动和关键价位，计算止损距离。
3. 解释主要风险。需要计算具体仓位时询问缺少的账户参数。

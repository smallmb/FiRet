---
name: trade-plan
description: 当用户需要整理入场条件、目标和风险时使用。
metadata:
  agent: risk
---
# 交易计划

## 工作流程

1. 确认证券、方向与计划周期，调用 price_history、technical_indicators 核对关键价位。
2. 整理触发条件、失效价位和目标，按给定价格计算盈亏比。
3. 使用用户提供的账户风险和仓位计算计划。缺少时给出计算方法，并说明跳空可能影响止损成交。

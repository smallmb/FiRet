---
name: multi-timeframe
description: 当用户需要比较不同周期的方向与冲突时使用。
metadata:
  agent: quant
---
# 多时间段检查

## 工作流程

1. 确认目标证券和周期。未指定时比较日线、周线、月线。
2. 对各周期调用 price_history、technical_indicators，记录趋势、动量和关键价位。
3. 用表格说明各周期的共识、冲突和适用的观察范围。

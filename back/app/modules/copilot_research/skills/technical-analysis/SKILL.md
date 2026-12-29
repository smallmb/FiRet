---
name: technical-analysis
description: 当用户需要分析趋势、动量与关键价位时使用。
metadata:
  agent: quant
---
# 技术分析

## 工作流程

1. 按目标证券和周期调用 price_history、technical_indicators。
2. 比较价格、成交量、均线与动量，使用实际高低点解释支撑与阻力。
3. 给出趋势判断、确认和失效条件，说明周期、复权和数据日期。

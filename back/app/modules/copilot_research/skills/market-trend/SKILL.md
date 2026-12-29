---
name: market-trend
description: 当用户需要梳理价格变化与量价关系时使用。
metadata:
  agent: quant
---
# 行情走势分析

## 工作流程

1. 调用 price_history 查询用户指定的时间范围。
2. 比较开收盘、区间高低点和成交量，使用实际价格解释趋势与关键位置。
3. 说明数据日期及对判断有影响的限制。

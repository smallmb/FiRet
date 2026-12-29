---
name: week-ahead
description: 当用户需要整理下周关注事项与关键价位时使用。
metadata:
  agent: macro
---
# 下周预告

## 工作流程

1. 使用 search_news 查找已公布日期的事件，按目标证券或市场筛选。
2. 有目标证券时调用 price_history 核对关键价位。
3. 按日期列出可验证的事项和可能影响，区分已确认日程与推测。没有可靠日历时聚焦已确认事件。

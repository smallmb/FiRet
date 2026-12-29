---
name: news-digest
description: 当用户需要合并新闻主题并解释影响时使用。
metadata:
  agent: equity
---
# 新闻摘要

## 工作流程

1. 调用 news_events 获取指定证券和时间范围的事件，必要时用 search_news 核对原文。
2. 合并转载，保留不同事件阶段。按与标的的关联和影响排序。
3. 概括主要事实、来源、发布时间和可能影响。报道数量不代表影响程度。

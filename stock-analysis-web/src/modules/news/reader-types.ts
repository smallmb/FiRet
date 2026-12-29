// 新闻阅读器的正文访问权限与原始来源信息属于新闻业务契约。
import type { NewsItem } from './api'
export interface ArticleSegment { text?: string; symbol?: string; href?: string; bold?: boolean; italic?: boolean }
export interface ArticleParagraph { type?: 'p' | 'ul'; segments?: ArticleSegment[]; items?: { segments: ArticleSegment[] }[] }
export interface ReaderArticle { paragraphs: ArticleParagraph[]; copyright?: string; show_source_link?: boolean; is_summary?: boolean }
export interface ReaderNewsItem extends NewsItem {
  url?: string | null
  country?: string
  source_code?: string
  article_access?: 'restricted' | 'public'
  article?: (ReaderArticle & { source_url: string; captured_at: string }) | null
}

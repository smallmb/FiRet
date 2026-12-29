import type { CopilotContext } from '../../copilot/copilot-state'
import { detailIdentity } from '../../instruments/detail/identity'

// 默认提示按导航上下文展示，发送后仍由研究工具查询实际数据。
export function starterPrompts(context: CopilotContext): string[] {
  if ('symbol' in context) {
    const isIndex = detailIdentity(context.symbol.replace(':', '-'), {}).kind === 'index'
    const name = context.name.trim() || (isIndex ? '这个指数' : '这只股票')
    return isIndex ? indexPrompts(name) : stockPrompts(name)
  }
  const slug = context.path.match(/^\/symbols\/([^/]+)/)?.[1]
  if (slug) {
    const kind = context.instrumentKind || detailIdentity(slug, {}).kind
    const name = context.instrumentName?.trim() || (kind === 'index' ? '这个指数' : '这只股票')
    if (kind === 'index') return indexPrompts(name)
    return stockPrompts(name)
  }
  if (/news/.test(context.path)) return [
    '总结近期重要市场新闻及其可能影响。',
    '哪些新闻事件值得进一步核实？',
    '概述当前市场表现和主要驱动因素。',
  ]
  return [
    '概述当前市场表现和主要驱动因素。',
    '分析近期市场新闻中的重要事件。',
    '哪些指数的走势出现明显分化？',
    '整理接下来值得关注的市场事件。',
  ]
}

function stockPrompts(name: string): string[] {
  return [
    `分析${name}近一个月的走势和关键价位。`,
    `分析${name}近期新闻的情绪和主要依据。`,
    `回顾${name}最近一期财报的主要变化。`,
    `比较${name}近五天和近三个月的表现。`,
  ]
}

function indexPrompts(name: string): string[] {
  return [
    `分析${name}近一个月的走势和关键点位。`,
    `哪些新闻事件可能影响${name}的表现？`,
    `分析${name}成分股近期的涨跌情况。`,
    `比较${name}近五天和近三个月的表现。`,
  ]
}


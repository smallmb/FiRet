// 新闻分类保留既有规则，直接导出有明确类型的业务函数。
import type { NewsItem, NewsPayload, NewsRules } from './api';
export { collapseDuplicateNews } from './duplicate-stories';
const NEWS_SOURCES = new Set(['news_api', 'postgresql']);
const NEWS_ID_PATTERN = /^(?:snapshot-[a-f0-9]{16}|rss-\d+)$/;
const SYMBOL_PATTERN = /^(?:(?:SSE|SZSE|BSE):\d{6}|HKEX:\d{5}|NYSE:[A-Z][A-Z0-9.\-]{0,14})$/;
const record = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === 'object' && !Array.isArray(value);
export function isNewsItem(item: unknown): item is NewsItem {
    return record(item) && typeof item.id === 'string' && NEWS_ID_PATTERN.test(item.id)
        && typeof item.title === 'string' && Boolean(item.title.trim())
        && typeof item.publisher === 'string' && Boolean(item.publisher.trim())
        && (item.published_at == null || typeof item.published_at === 'string' && Number.isFinite(Date.parse(item.published_at)))
        && typeof item.headline_only === 'boolean'
        && (item.url == null || typeof item.url === 'string')
        && (item.summary == null || typeof item.summary === 'string')
        && Array.isArray(item.symbols) && item.symbols.every(symbol => record(symbol)
        && typeof symbol.code === 'string' && SYMBOL_PATTERN.test(symbol.code) && typeof symbol.name === 'string');
}
export function newsActivityCategories(item: Pick<NewsItem, 'title' | 'summary' | 'symbols'>): string[] {
    const text = `${item?.title || ''} ${item?.summary || ''}`.toLowerCase();
    const categories = new Set<string>();
    if (/(财报|财务报表|财务报告|年报|半年报|季报|季度报告|业绩|营收|营业收入|净利润|毛利率|现金流|earnings|revenue|net income|financial results|quarterly results)/i.test(text))
        categories.add('financial_statement');
    if (/(分析师|研报|研究报告|目标价|评级|首予|首次覆盖|维持.*(?:买入|增持|持有|卖出|中性)|(?:上调|下调).{0,12}评级|price target|analyst|overweight|underweight|upgrade|downgrade)/i.test(text))
        categories.add('recommendation');
    if (/(esg|可持续发展|环境责任|社会责任|公司治理|碳排放|气候|监管|处罚|合规|反垄断|sustainability|climate|regulatory|compliance)/i.test(text))
        categories.add('esg');
    if (/(增持|减持|回购|并购|收购|合并|重大合同|签署协议|中标|融资|上市|发行股份|股权变动|insider|acquisition|merger|buyback)/i.test(text) || (Array.isArray(item?.symbols) && item.symbols.length > 0))
        categories.add('press_release');
    return [...categories];
}
export function newsMarketCategory(item: Pick<NewsItem, 'title' | 'summary' | 'symbols' | 'market'>): string {
    const explicit = String(item?.market || '').toLowerCase();
    if (['stock', 'etf', 'crypto', 'forex', 'index', 'futures', 'bond', 'economic'].includes(explicit))
        return explicit;
    // 按标题中的市场特征区分指数与关联个股，避免把地区编码当作资产类型。
    if (/上证指数|沪指|深证成指|创业板指|恒生指数|恒指|沪深300|纳斯达克指数|标普500指数/.test(item.title)) return 'index';
    if (/国债|政府债券|美债收益率/.test(item.title)) return 'bond';
    if (/离岸人民币|外汇|汇率|美元指数|兑美元/.test(item.title)) return 'forex';
    if (/期货|主力合约|WTI原油|布伦特原油/.test(item.title)) return 'futures';
    if (/A股|港股|个股|涨停|跌停|股价|股份回购/.test(item.title)) return 'stock';
    if (Array.isArray(item?.symbols) && item.symbols.length > 0)
        return 'stock';
    return /(gdp|cpi|ppi|pmi|非农|通胀|利率决议|央行|货币政策|国债收益率|失业率|采购经理|经济数据|经济增长|零售销售|制造业指数)/i.test(`${item?.title || ''} ${item?.summary || ''}`) ? 'economic' : 'unknown';
}

// 保留关联股票的综合报道，隐藏仅属于已停用市场的新闻分类内容。
export function isVisibleMarketNews(item: Pick<NewsItem, 'title' | 'summary' | 'symbols' | 'market'>): boolean {
  const explicit = String(item.market || '').toLowerCase()
  if (['forex', 'futures', 'crypto'].includes(explicit)) return false
  if (item.symbols.length) return true
  return !['forex', 'futures', 'crypto'].includes(newsMarketCategory(item))
}
export function isNewsPayload(data: unknown): data is NewsPayload {
    if (!record(data))
        return false;
    if (data.source === "postgresql" && Array.isArray(data.items) && !data.items.length && data.has_more === false) return true;
    const anchor = data.as_of || data.fetched_at;
    return typeof data.source === 'string' && NEWS_SOURCES.has(data.source)
        && typeof anchor === 'string' && Number.isFinite(Date.parse(anchor))
        && Array.isArray(data.items) && data.items.every(isNewsItem)
        && new Set(data.items.map(item => item.id)).size === data.items.length;
}
export const newsRules: NewsRules = { isNewsPayload, newsActivityCategories, newsMarketCategory };

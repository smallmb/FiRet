# 新闻流

`/#/news-flow/` 使用 NewsFlowPage 和 NewsArticle。宽屏首次进入预览第一篇，阅读区默认占 40%，窄屏选中后全屏阅读。筛选与选中文章写入 URL，历史文章以 `?article=rss-编号` 分享。正文缺失时展示摘要或仅标题提示，并提供可用的原文地址。

## 数据与刷新

页面可见时每 30 秒刷新 `GET /api/v1/news`。历史分页调用 `GET /api/v1/news/articles?before=编号`，文章详情调用 `GET /api/v1/news/articles/编号`。游标取未合并列表的最后一条，按发布时间和编号降序排列。时间使用北京时间，日期精度的公告只显示日期。接口异常时保留已加载内容并提示重试。页面不加载本地样本。

日常运行需同时启动 PostgreSQL、后端、采集进程及 Vite。RSSHub 来源还需要本地 RSSHub 服务。前端轮询只读取已采集的记录。

## 旧版迁移记录

以下内容仅保留历史对照依据，旧模板、样本及回退方式已停用。

### 新闻流展示框架

入口：`http://127.0.0.1:5174/#/news-flow/`。顶部新闻下拉左栏的“新闻”和“新闻流”同级；新闻流复用原站产品菜单中完整的图标入口，点击后进入独立页面。

### 直接采用的网址源码

参考地址为 [TradingView 新闻流](https://cn.tradingview.com/news-flow/)。本轮读取公开 HTML、实际运行后的新闻组件结构以及页面实际加载的 JavaScript/CSS；不是按截图重新设计。原站未提供其私有 React/TypeScript 工程源码，本地使用现有原生模块方式适配已公开的编译产物。

| 原始资源 | 采用内容 | 本地实现 |
|---|---|---|
| `news_screener.4c5decf80679254de28b.js` | `L` 分栏组件的 40% 默认右栏与指针调整，`A` 的 URL 同步，`Re` 的新闻选择和阅读状态组织 | `public/static/js/news/news-flow.js` |
| `72415.c8a654c5a8441c6ecc8c.css` | `container-CHf2jvhz`、`header-aG8fNAlb`、`label-Be5Kktvo`、`filtersBar-aG8fNAlb`、表格区域 | 已有同版本本地 CSS |
| `50148.93de10d1362a11d0ea37.css` | `container-BSh55yQy`、左右栏、321px 最小宽度、分栏条、`storyContainer-nBTauKVj` | 已有同版本本地 CSS |
| `73824.83f03c8f55a1c9267375.css` | 新闻表头、113px/87px 列、列表分隔与布局 | 本地文件与本次下载的公开原件字节完全一致 |
| `94516`、`61330` 原始 CSS | `article-iseopIp3`、`header-W3vB3mvu`、`title-W3vB3mvu` 等四列/紧凑结构 | 保留实际类名及内部结构，通过列表自身宽度切换响应类 |
| `19329` 等原始 CSS | `pill-eTfGDaEr`、`activeArea-xzAtFmlE`、原生过滤器按钮结构 | 保留原始嵌套与类名 |
| `20308.1764f83615cd74a1b492.js` | `ScreenerHeader` 中的筛选列表、分组搜索、值选择、标题工具栏、重置/移除与全选分支 | `public/static/js/news/news-flow.js`；静态枚举和原始图标在 `public/static/js/news/news-filter-options.js` |
| `64211.8b362b9e3aebe39c18aa.js` 与 `5104/82723`、`3941`、`64239` 等 CSS | `PopoverKeyboardNavigator` 相关结构，按钮下方定位、固定头尾、滚动列表、勾选框和输入框 | 沿用 `contentDefaultAppearance-g8RohgNX`、`flex-go0ZeNQF`、`background-NQom5I8Z` 等原始类名，本地使用原生 Popover 顶层显示 |
| `64364.5d03c1f3f6096939d7b3.css`、`99888.2930f5d61ac274dc4017.css`、`57998.3e766b7ecb997f205243.css` | 原站异步打开的更多商品搜索输入框、滚动列表、分区标题 | 保存为 `public/assets/news-filter-*.css`，仅将空状态 SVG 地址替换为已有本地资源；复用已有 `20953` 的商品行及 `18640` 的操作按钮样式 |
| `91774` 原始 CSS | 阅读文章容器与小标题排版 | `container-bgeA9NCs`、`title-uMCpyBsQ` 等 |
| 原站产品导航模板 | 新闻流入口及原始 28px SVG | 顶部新闻下拉左栏 |

`public/static/css/news-flow.css` 仅补充宿主适配、滚动、语义列表包装、本地历史预览、失败状态、原生浮层定位和窄屏限制，不另建一套新闻组件排版。原有 CSS 中资源地址的本地替换保留不变。

公开源码证据位于 `C:/Users/MllM/.codex/visualizations/2026/11/03/01a19f56-4da7-7372-a8fd-df1fb36822a6/`：

- `news-flow-live-source.json`：实际加载的资源清单、新闻组件和阅读区结构。
- `news-source-manifest.json`：本次直接下载的 JS/CSS 地址、字节数及 SHA-256。
- `news-semantic-dom.json`、`news-design-tokens.json`：技能原始提取器结果。
- `news-source-styles.json`：代表节点的实际样式与变量。
- 源码文件和验证截图；截图仅用于完成后的验证。
- `news-filter-code-manifest.json`：本轮读取的筛选器编译 JS 地址、大小和 SHA-256。
- `news-filter-*-source.json`：添加列表、提供商、市场、企业活动、国家/地区、商品、自选表及异步商品搜索的实际运行 DOM。
- `news-filter-grouped-search-source.json`、`news-filter-selected-pills.html`：跨分类搜索、已选分组与原始条件按钮。

### 数据边界

新闻页面优先从同源 `/api/v1/news` 获取数据，Vite 将 `/api` 代理到本机 `127.0.0.1:8000`。原有样本在 `public/news-preview.json`，后端暂未配置外部新闻源时，将其标记为本地回退；后端不可用时浏览器也可直接读取这份回退文件。历史样本共 130 条，仍按现有权限和正文范围展示；最新样本发布时间为 2026-11-03 15:22:26 GMT+8。

新闻后端位于 `D:/veiw agnet/back/`，使用 Python/FastAPI 和 HTTPX，当前支持经配置的 JSON HTTP API、来源字段映射、60 秒内存缓存、10 秒请求超时、4 MB 响应上限及本地样本回退。外部来源仍未配置，不执行远程新闻抓取；RSS、HTML 等格式待新闻源确定后添加来源适配器。当前阶段没有持续采集、数据库写入、订阅或账户能力。原有 Reuters 权限状态保持不变。

展示模型：

| 字段 | 含义 |
|---|---|
| `source` | `news_api` 为后端 JSON 来源，`local_snapshot` 为本地历史回退 |
| `data_mode` | `live`、`stale_cache`、`local_fallback` 或 `browser_fallback` |
| `provider`、`warning` | 展示的数据源名称与回退/缓存状态 |
| `as_of`、`fetched_at` | 最新原始发布时间、后端抓取时间（ISO 8601） |
| `items[].id` | 根据原文地址生成的稳定样本 ID |
| `title`、`published_at`、`publisher` | 原始新闻标题、发布时间与发布方 |
| `url` | 原文地址，可缺失；只允许 HTTP/HTTPS |
| `headline_only` | 样本是否标记仅标题权限 |
| `symbols` | 关联股票的完整代码和名称 |
| `sample_type` | 原文参照为 `static_reference`，摘要排版样例为 `static_reference_summary` |
| `reference_url`、`captured_at` | 可选参照页面与采集时间，权限页也记录来源 |
| `article_access` | `restricted` 表示已核对原站访问权限提示 |
| `country`、`market` | 新样例的国家/市场；无证据则记为 `unknown`，不从标题猜造分类 |
| `article.source_url`、`article.captured_at` | 可选静态正文的公开参照页面与保存时间 |
| `article.paragraphs[].segments` | 文本 `{text}` 可附带布尔 `bold`、`italic` 和 HTTP/HTTPS `href`；或关联股票 `{symbol}`，不接受来源 HTML |
| `article.paragraphs[].type`、`items` | 缺省为段落；`ul` 为项目列表，`items[].segments` 使用同一校验规则 |
| `article.copyright`、`show_source_link`、`is_summary` | 来源版权、是否有来源阅读按钮、是否为排版摘要 |

市场、国家/地区过滤器按明确记录的范围筛选；旧样例为中国股票，新商业通讯样例含 NYSE 商品并标记美国，不显示“中国股票”标签；无法确认分类的 Reuters 参照保留未知。企业活动的结构化分类未收录，选择这些条件返回空结果，不从标题猜造分类。

筛选器静态选项来自原站公开组件：9 个提供商、8 类市场、5 类企业活动和 89 个国家/地区（含经济体 Top 20）。国家图标优先复用本地原站资源，补存 13 个缺少的原始 SVG。运行时均为本地地址，不向原站请求新闻、商品搜索或账户服务。

### 交互

- 六类筛选：自选表、商品、市场、企业活动、国家/地区、提供商。
- 原站按钮锚定弹层，无全屏遮罩；类别返回、搜索、跨分类搜索、即时多选、已选置顶分组、全选/取消全选、单类重置、移除按钮和条件上的关闭图标。
- 提供商、市场和企业活动提供全选；国家/地区保持原站没有全选页脚的结构。搜索只改变可见选项，保留其他已选值。
- 商品快速列表和“更多商品”搜索界面仅检索本地样例的关联股票（含中联重科、明阳电气、NIQ、Donaldson）；名称、完整代码和数字代码可搜索，按 Enter 可选择，不提供远程代码/ISIN/CUSIP 搜索。
- 自选股读取现有浏览器 `replica-favorites`，没有登录或云端同步。
- 原站未登录时部分自选表或多选操作会弹账户推广；本地框架使用已有收藏和本地选择状态验证交互，不接登录和订阅服务。工具栏保留直接“重置”入口。
- 搜索框上下键导航、Enter/空搜索下的空格选择、Escape 关闭并恢复触发按钮焦点；外部点击关闭、重复点击触发按钮关闭、Alt+Shift+F 打开添加面板。
- 点击或键盘打开文章，桌面分栏阅读；指针和方向键调整分栏，Home 恢复默认宽度。
- 窄屏单独阅读，返回列表；原文和复制本地新闻链接。
- 查询条件与选中文章同步 URL，刷新保持原状态。
- 筛选值使用原站枚举，保留本项目既有 URL 参数名；旧地址中的 `Reuters`、`中国股票`、`中国` 分别兼容为 `reuters`、`stock`、`cn`。
- 加载、空结果、格式错误、网络失败和重试；新闻文本转义及原文协议限制。

后端使用 Python/FastAPI，启动说明和来源环境变量见 `D:/veiw agnet/back/README.md` 及 `.env.example`。目前 JSON 适配器可把来源的数组和字段路径映射到统一模型；确定具体来源后再按其授权、鉴权和响应格式补足适配。不在 DOM 渲染函数中处理网络采集。

### 当前桌面阅读布局

点击新闻后默认左侧列表约 400 CSS 像素，右侧阅读区使用剩余宽度。公开文章的正文最大 680px；阅读容器宽度达到 1188px 时，整个文章为 1124px 居中，正文 680px、侧栏 380px、列间距 64px，标题横跨两列；较窄桌面按正文、侧栏、来源推荐堆叠。权限页为独立 680px 容器。该适配覆盖原始样式的 40% 默认阅读栏；打开概览/分类中的文章和直接打开带文章参数的新闻流使用同一布局。

保留分隔条拖动和方向键调整，Home 恢复上述默认布局；关闭阅读区后列表铺满。当前只开发、验证桌面端，既有手机行为不在本轮优化范围内。

### 完整文章视图

按用户图一对应的 [中联重科公开文章](https://cn.tradingview.com/news/gelonghui:7137ba4f3e3f9:0/) 核对实际 DOM 和 `story.1e191060c86e2ccef342.js`，在侧栏采用原始面包屑、来源 Logo、完整标题样式、发布时间/复制、股票标签、正文段落与内链、来源/中国股票标签和来源阅读按钮。原始结构与来源摘要位于本次可视化目录 `news-article/`。

两套 Gelonghui 明暗 SVG 已保存为本地文件，中联重科股票图标复用已有资源。正文按结构化纯文本渲染并转义，股票片段必须属于文章已关联股票；错误正文退回缺失说明。仅标题标记优先于任何传入正文，不能借此显示受限内容。

静态原文示例 ID：`snapshot-cc61b9f40407720f`，来源原文为 `https://www.gelonghui.com/news/5342664`。原有 21 条 Reuters 仍为仅标题，其余旧样本仍未保存正文。没有把示例正文复制到其他标题，也没有接入真实新闻服务。

### 多来源完整布局与样例

共比较五篇原文的实际 DOM 与公开 story 脚本：中联重科、明阳电气、NIQ、Donaldson 及 Reuters 股汇报道。公开文章共用正文、关联商品图表、最新消息及同提供商更多新闻的框架；内容和权限决定具体模块，不能断言所有新闻完全同排版。

- 明阳电气：`snapshot-7bbacfd8e5e07fa8`，[参照](https://cn.tradingview.com/news/gelonghui:249277e2be3f9:0/)，本地短文摘要。
- NIQ：`snapshot-f5deaf25cfe76ef8`，[参照](https://cn.tradingview.com/news/business_wire:6ee4806b72a9f:0/)，段落、加粗、斜体、列表、外链及版权的排版摘要。
- Donaldson：`snapshot-e53cdc46a073010d`，[参照](https://cn.tradingview.com/news/business_wire:aa616a81a01d2:0/)，第二篇商业通讯排版摘要，验证同来源推荐及切换。
- Reuters：`snapshot-e3cb84cf52707742`，[参照](https://cn.tradingview.com/news/reuters.com,2026:newsml_L3S46K0DA:0/)，原站访问权限提示，没有公开正文。

图表只保留框架，分析按钮禁用；涨跌幅为明确标注未接入的横杠，不绘制虚构行情。推荐内容来自同一份本地样例，排除当前文章，点击共用阅读选择逻辑。来源图标与关联商品图标均为本地静态 SVG。

本轮未引入表格、视频或图片正文块：所核对的样例没有这些正文类型；不以这五篇推断所有提供商的全部内容类型。新增段落模型仍进行类型、长度、股票归属和链接协议校验，正文失效时回退缺失提示。

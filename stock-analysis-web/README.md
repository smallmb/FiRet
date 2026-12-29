# 股票市场智能分析前端

Vue 3 + TypeScript + Vite 提供页面宿主和哈希路由，现有业务界面由本地 HTML、原生脚本和保存的行情数据呈现。证券详情中尚未保存的页面使用共用模板；新闻优先请求同源后端，失败时回退到本地历史样本。

## 启动与验证

在本目录运行，或双击 `start_front.bat`：

```powershell
# 安装锁定的依赖并启动前端。
npm ci
npm run dev
```

默认地址为 `http://127.0.0.1:5174/`，新闻接口通过 `/api` 代理到 `http://127.0.0.1:8000`。可在 `.env.local` 中配置 `VITE_API_PROXY_TARGET`。

```powershell
# 校验路由与资源、运行服务检查及浏览器回归，最后构建生产目录。
npm run check:frontend
npm run test:unit
npm run test:e2e -- --workers=1
npm run build
```

## 目录职责

```text
src/
  components/ReplicaPageHost.vue  同源 iframe、路由与浏览器历史同步
  router/                        Vue 路由入口
  services/                      市场与证券 API 服务适配
  types/                         API 与业务类型
  mocks/                         有来源标注的演示数据
public/
  snapshot-home.html             首页主视觉
  symbol-detail.html             动态证券详情模板
  replica-routes.json            自动生成的静态路由清单
  markets/、news/、symbols/等     保留原 URL 的业务页面
  static/js/                     自有交互脚本与共享导航模板
  static/css/                    自有补充样式
  static/data/                   行情与证券目录数据
    symbols/                     五只 A 股的历史与财务快照
    markets/                     中国市场与指数快照
  assets/                        实际引用的原页面样式、字体、图片与媒体
  vendor/                        自动生成的首页动画、开源图表及许可证，不提交
vendor/                          首页动画的 TypeScript 源码
scripts/check-frontend.mjs        路由同步和本地资源完整性检查
scripts/build-charts.mjs          从 npm 依赖准备静态页使用的独立图表模块
e2e/                             页面交互、历史、权限和响应式回归
docs/                            API 协议及新闻功能说明
```

## 页面维护

- 启动和构建前会根据 `public/**/index.html` 自动同步路由，不手工添加不存在的页面地址。单独更新清单运行 `npm run sync:routes`。
- 页面路径保持兼容，脚本、样式和数据统一放到 `public/static/`。新闻样本留在根目录，因为后端也读取同一文件。
- 删除页面时同时检查共享导航、正文链接、脚本生成入口和资源依赖；证券详情还存在共用模板，不能只按静态清单判断链接失效。
- 首页只展示主视觉；市场页直接保存行情与新闻模块，避免再次请求整张首页或重复加载隐藏内容。
- 回归测试固定使用本地新闻样本，因此不受本机后端启动状态影响；日常页面仍优先读取后端。
- 保存的行情、财务和新闻继续显示其来源与更新时间；示意走势、缺失数据和文章访问权限按实际状态展示。
- 市场首页指数使用 Lightweight Charts 与 `static/data/markets/indices-overview.json` 中 11 个指数、6 个周期的官网公开历史快照，支持面积图、真实 OHLC 蜡烛图及完整视图；并未接入实时行情。
- 后续地区内容限定中国大陆、中国香港，验证以桌面端为准。新地区没有页面或数据时明确显示待完善。

2026-11-04 清理后保留 187 条静态路由、189 个 HTML（含首页与动态模板）。删除了无实际入口的历史详情、作者及脚本页面，保留市场、证券、图表、筛选和新闻功能。

## 分时图表与展示样本（2026-11-05）

市场首页、指数详情及股票详情的“1天”图表读取后端已入库的真实一分钟行情。前端每 60 秒查询一次数据库接口，采集器独立运行、盘中每 5 分钟同步。图表按上海时区显示实际交易时间，标注来源和数据截至时间；没有当天数据时显示最近可用交易日，不宣称为实时行情。

香港指数暂缺已核验的 AKShare 分钟接口，其“1天”范围显示明确提示，不使用日 K 或示例曲线替代。香港个股支持分时，但来源缺失开盘价时禁用蜡烛图，保留真实收盘分时线。

其他周期仍沿用保存的展示样本：内地读取历史快照，香港指数样本按本地曲线缩放生成。页面和导出图片均明确标注示例数据，后续可继续替换为数据库日线。

`chart-presentation.js` 与 `chart-presentation.css` 统一管理坐标轴、十字光标、OHLC 信息、缩放、价格/百分比切换和 PNG 导出。切换面积图/蜡烛图、展开图表和调整窗口大小时保留当前观察范围，周期切换或重置时重新适配范围。中国大陆及香港展示采用红涨绿跌。

实现参考 [官方悬停提示教程](https://tradingview.github.io/lightweight-charts/tutorials/how_to/tooltips)、[时间轴配置](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/TimeScaleOptions) 和 [图表截图接口](https://tradingview.github.io/lightweight-charts/docs/api/interfaces/IChartApi#takescreenshot)。检查以桌面端为准。

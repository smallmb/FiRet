# FiReT 前端应用

基于 **Vue 3 + TypeScript + Vite** 构建的股票研究与 AI 助手工作台前端，提供市场总览、个股研究、宏观经济、选股器、图表工作台、新闻追踪、系统设置与右侧分栏 AI 研究助手。

## 技术栈

- **框架与路由**：Vue 3、Vue Router、Pinia、TypeScript、Vite
- **界面与样式**：Tailwind CSS、Reka UI、Lucide Vue、Motion Vue
- **图表与可视化**：Lightweight Charts、AntV G2
- **AI 交互**：Vercel AI SDK、Assistant UI Vue

## 本地开发与构建

需要 Node.js 22.12 或更高版本，在 `stock-analysis-web` 目录执行：

```powershell
# 安装锁定依赖
npm ci

# 启动开发服务器（默认 http://127.0.0.1:5174/）
npm run dev
```

开发环境下 `/api` 请求默认代理至 `http://127.0.0.1:8000`，可在 `.env.local` 中通过 `VITE_API_PROXY_TARGET` 覆盖后端地址。

```powershell
# 资源与路由完整性校验
npm run check:frontend

# 单元测试
npm run test:unit

# 端到端测试
npm run test:e2e -- --workers=1

# 类型检查与生产构建
npm run build
```

## 目录结构

```text
stock-analysis-web/
├── src/
│   ├── layout/          # 全局导航栏、搜索弹层与主题布局
│   ├── modules/         # 按业务域划分的页面与组件
│   │   ├── home/        # 首页
│   │   ├── market/      # 市场总览、指数行情、市场广度与选股器
│   │   ├── stocks/      # 个股详情、财务、技术评级、公告与情绪分析
│   │   ├── instruments/ # 跨品类证券详情路由与数据适配
│   │   ├── charts/      # 原生图表工作台与 AI 助手面板
│   │   ├── copilot/     # 全局 AI 分栏状态管理
│   │   ├── economy/     # 宏观经济指标与收益率曲线
│   │   ├── news/        # 新闻概览、新闻流与文章阅读器
│   │   └── settings/    # 模型配置、数据源与联网搜索设置
│   ├── pages/           # 首页、404 与路由地址兼容定义
│   ├── platform/        # HTTP 客户端与主题切换基础设施
│   ├── router/          # Vue Router 路由表与导航守卫
│   ├── services/        # 后端 API 服务封装
│   └── types/           # TypeScript 接口与业务类型定义
├── public/              # 静态资源、图标、地图数据与第三方图表模块
├── vendor/              # 首页 Canvas 背景动画源码
├── scripts/             # 前端构建与资源校验脚本
└── e2e/                 # Playwright 端到端测试套件
```

更多架构、AI 能力与后端配置说明参见根目录 [技术文档索引](../docs/README.md)。

# FiReT

**面向股票研究的金融数据与 AI 助手工作台。**

FiReT 将市场行情、个股资料、新闻和研究工具放在同一个工作空间，支持在当前页面打开 AI 助手，围绕证券、时间范围和具体问题开展研究。

![FiReT 产品演示封面](docs/media/firet-cover.png)

[观看中文 / English 双语演示视频（MP4，约 29 秒）](docs/media/firet-overview.mp4) · [下载双语字幕（SRT）](docs/media/firet-overview.srt)

## 功能

- **市场总览**　浏览主要指数、走势和市场数据。
- **股票研究**　查看个股行情、不同时间区间、财务、新闻和技术指标入口。
- **新闻追踪**　浏览新闻流、筛选来源并查看事件详情。
- **AI 研究助手**　在侧栏或浮窗中发起研究，查看思考与工具调用过程，管理会话和研究技能。
- **模型配置**　通过设置页填写 OpenAI 兼容 API 地址和密钥，获取模型列表、选择模型并测试连接。

## 界面预览

### 市场总览

![市场总览页面](docs/media/market.png)

### 股票研究与 AI 分栏

![股票详情与 AI 助手分栏](docs/media/assistant.png)

截图为本地运行时的实际界面。行情和新闻随数据源及采集时间变化，截图不代表实时行情。

## 技术组成

| 模块 | 技术 |
| --- | --- |
| 前端 | Vue 3、TypeScript、Vite、Reka UI |
| 后端 | Python、FastAPI、SQLAlchemy、Alembic |
| 数据 | PostgreSQL、AKShare、TA-Lib |
| AI | Vercel AI SDK、Assistant UI Vue、OpenAI 兼容接口 |

## 本地开发

准备 Python 3.12、Node.js 22.12 或更高版本、npm 和 PostgreSQL。创建本地数据库与账号后，将 `back/.env.example` 复制为 `back/.env`，按实际连接信息修改 `DATABASE_URL`。密钥仅保存在本机配置或应用设置中。

在项目根目录安装依赖并执行数据库迁移。

```powershell
py -3.12 -m venv back/.venv
back/.venv/Scripts/python.exe -m pip install -r back/requirements.txt
npm ci --prefix back/app/adapters/news_ai
npm ci --prefix stock-analysis-web
Set-Location back
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe main.py
```

在另一个终端启动前端。

```powershell
Set-Location stock-analysis-web
npm run dev -- --host 127.0.0.1 --port 5174
```

访问 [本地工作台](http://127.0.0.1:5174/)。首次使用时在设置页配置模型服务。行情和新闻的采集、回填及数据口径见 [后端说明](back/README.md)。

## 项目结构

```text
stock-analysis-web/     Vue 前端
back/app/               后端业务模块、适配器和入口
back/migrations/        数据库迁移
back/tests/             后端测试
docs/                   设计与开发文档、演示素材
```

进一步阅读 [技术文档索引](docs/README.md)：[系统架构与数据采集](docs/系统架构与数据采集.md)、[数据库设计](docs/数据库设计.md)、[AI SDK 接入规范](docs/AI%20SDK接入规范.md)、[AI 技能运行机制](docs/AI技能运行机制.md)、[新闻情绪与事件分析](docs/新闻情绪与事件分析.md) 和 [联网搜索接入](docs/联网搜索接入.md)。

## 质量检查

```powershell
Set-Location stock-analysis-web
npm run test:unit
npm run build
```

演示视频可用 `scripts/render-promo.py` 从 `docs/media/` 中的截图重新生成。生成环境需要 Pillow、imageio-ffmpeg 和 Windows 微软雅黑字体。

## 许可与说明

项目使用 [MIT 许可证](LICENSE)。第三方依赖、数据和品牌标识遵循各自的许可与使用条款。数据仅供研究参考，投资决策需自行判断。

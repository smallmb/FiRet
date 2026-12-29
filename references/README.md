# FiReT 本地参考项目

双击 [Start.cmd](Start.cmd) 输入序号。脚本只启动选中的项目，首次使用会联网为该仓库安装依赖。命令行项目在终端操作，网页项目在服务就绪后按下表打开。请用 Ctrl+C 停止，双服务项目的后端日志在 logs 目录。

|序号|项目|访问地址或类型|启动说明|
|---:|---|---|---|
|1|FinRobot|[本机 5211](http://127.0.0.1:5211/)|FinRobot 桌面版的网页开发模式，后端 8321 · [上游](https://github.com/AI4Finance-Foundation/FinRobot)|
|2|StockAI|桌面窗口|Windows Tauri 桌面版，需要 Rust 和 WebView2 · [上游](https://github.com/hyhmrright/StockAI)|
|3|AstraLedger-Research|[本机 5213](http://127.0.0.1:5213/)|需 backend/.env 和 PostgreSQL、Redis、Milvus、Neo4j，后端 8313 · [上游](https://github.com/zxingwangz/AstraLedger-Research)|
|4|TradingAgents|命令行|交互式命令行，启动后按上游指引配置远程服务 · [上游](https://github.com/TauricResearch/TradingAgents)|
|5|AI-Trader|[本机 8512](http://127.0.0.1:8512/)|量化回测网页，不启动交易或结算进程 · [上游](https://github.com/HKUDS/AI-Trader)|
|6|daily_stock_analysis|[本机 8316](http://127.0.0.1:8316/)|仅启动 Web 服务，首次构建网页 · [上游](https://github.com/ZhuLinsen/daily_stock_analysis)|
|7|EventAlpha-LM|[本机 8511](http://127.0.0.1:8511/)|Streamlit 事件分析演示 · [上游](https://github.com/DaVVinCi/EventAlpha-LM)|
|8|PokieTicker_A|[本机 5218](http://127.0.0.1:5218/)|需 config.yml 和独立 MySQL 数据库，建表脚本为 init.sql，后端 8318 · [上游](https://github.com/PRCABK/PokieTicker_A)|
|9|FlashQuant|命令行|单轮检查，禁用推送和个股模型扩展 · [上游](https://github.com/pipi-520/FlashQuant)|
|10|FinSage|命令行|需要 .env 中的远程 API 配置，交互模式关闭 RAG · [上游](https://github.com/oldoldtea/FinSage)|
|11|valuecell|[本机 5221](http://127.0.0.1:5221/)|本地 Web 服务，使用上游独立数据库和配置，后端 8322 · [上游](https://github.com/ValueCell-ai/valuecell)|
|12|TradingAgents-CN|[本机 5222](http://127.0.0.1:5222/)|已部署社区版单端口服务，数据库仅监听本机 27322 和 16322，遵循上游混合许可 · [上游](https://github.com/hsliuping/TradingAgents-CN)|
|13|shadcn-vue|[本机 5223](http://127.0.0.1:5223/)|运行当前组件文档，历史邮件示例见 deprecated/www/src/examples/mail · [上游](https://github.com/unovue/shadcn-vue)|

## 使用边界

- 使用 PowerShell 7、Git、uv、Node.js 22 或更高版本。部分项目使用 Bun、pnpm 或 Rust。Python 环境位于各自的 .venv。首次安装会执行上游项目及依赖的构建脚本。
- 每个项目的 Git 工作区放在 sources 下，保留默认分支最新一次提交和上游许可证。具体提交见 [projects.json](projects.json)。sources 与 logs 不会加入 FiReT 主仓库。
- 不复制 FiReT 的数据库连接和 API 密钥。需配置的项目参考其 README 和示例文件，使用独立数据库，避免指向 FiReT 的数据。仅使用远程模型选项。第三方程序可能读取当前终端已有的环境变量。
- EventAlpha-LM 默认使用样例。AI-Trader 选择上游独立回测界面。FlashQuant 仅检测一轮不推送。FinSage 关闭 RAG。StockAI 通过 Windows 构建配置覆盖原本的 macOS 启动步骤。shadcn-vue 展示当前组件库，[邮件列表](sources/shadcn-vue/deprecated/www/src/examples/mail/components/MailList.vue) 属于旧版源码。
- 端口已避开 FiReT 的 5174 和 8000。双服务模式只管理本次创建的后端，端口冲突会停止启动。脚本不会自动创建外部数据库或启动 Docker 集群。ValueCell 使用上游自身的本机初始化逻辑。
- 通过自检表示版本、入口和前端清单匹配。安装状态、数据库、账号及第三方 API 连通性仍需分别验证。

## 常用命令

在本目录使用 PowerShell 7。建议用独立进程启动，避免影响当前终端环境变量。

```powershell
# 只检查源码与版本，不安装依赖
pwsh.exe -NoProfile -File .\Start.ps1 -Name FinRobot -Check

# 安装指定项目的运行依赖
pwsh.exe -NoProfile -File .\Start.ps1 -Name EventAlpha-LM -InstallOnly

# 启动单个项目
pwsh.exe -NoProfile -File .\Start.ps1 -Name EventAlpha-LM
```

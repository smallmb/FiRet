@echo off
chcp 65001 >nul
setlocal
if not exist "%~dp0main.py" (
    echo 后端启动文件不存在：%~dp0main.py
    pause
    endlocal & exit /b 1
)
pushd "%~dp0"
if errorlevel 1 (
    echo 无法进入后端目录：%~dp0
    pause
    endlocal & exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (
    echo 未找到 Python 启动器 py，请先安装 Python 3.12。
    pause
    popd
    endlocal & exit /b 1
)
where pwsh.exe >nul 2>nul
if errorlevel 1 (
    echo 未找到 PowerShell 7 启动器 pwsh.exe。
    pause
    popd
    endlocal & exit /b 1
)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv ".venv"
if errorlevel 1 (
    echo 创建 Python 虚拟环境失败。
    pause
    popd
    endlocal & exit /b 1
)
"%~dp0.venv\Scripts\python.exe" -c "import akshare, fastapi, httpx, dotenv, sqlalchemy, psycopg, uvicorn, alembic, exchange_calendars, docx, pptx, openpyxl, xlrd, striprtf" >nul 2>nul
if errorlevel 1 (
    echo 正在为项目虚拟环境安装后端依赖，首次安装需要一些时间……
    "%~dp0.venv\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 (
        echo 后端依赖安装失败，请检查网络和 Python 3.12 安装。
        pause
        popd
        endlocal & exit /b 1
    )
)
rem 设置页可随时启用模型，首次启动时按锁文件准备服务端 SDK。
if not exist "app\adapters\news_ai\node_modules\ai\package.json" (
    call npm.cmd --prefix "app\adapters\news_ai" ci --omit=dev --no-audit --no-fund
    if errorlevel 1 echo 新闻模型依赖安装失败，请检查 Node.js 及网络。其他功能仍可使用。
)
pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\infra\ensure-postgres.ps1"
if errorlevel 1 (
    pause
    popd
    endlocal & exit /b 1
)
"%~dp0.venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (
    echo 数据库迁移失败，请检查 back\.env 和 PostgreSQL 日志。
    pause
    popd
    endlocal & exit /b 1
)
pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\infra\start-market-collector.ps1"
if errorlevel 1 (
    echo 分钟行情采集器启动失败。
    popd
    endlocal & exit /b 1
)
"%~dp0.venv\Scripts\python.exe" main.py
set "exitCode=%errorlevel%"
if not "%exitCode%"=="0" pause
popd
endlocal & exit /b %exitCode%

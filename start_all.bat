@echo off
chcp 65001 >nul
setlocal
if not exist "%~dp0back\main.py" (
    echo 新闻后端启动文件不存在。
    pause
    exit /b 1
)
if not exist "%~dp0stock-analysis-web\start_front.bat" (
    echo 前端启动文件不存在。
    pause
    exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (
    echo 未找到 Python 启动器 py，请先安装 Python 3.12。
    pause
    exit /b 1
)
where pwsh.exe >nul 2>nul
if errorlevel 1 (
    echo 未找到 PowerShell 7 启动器 pwsh.exe。
    pause
    exit /b 1
)
where node >nul 2>nul
if errorlevel 1 (
    echo 未找到 Node.js，请先安装 Node.js 并加入 PATH。
    pause
    exit /b 1
)
where npm >nul 2>nul
if errorlevel 1 (
    echo 未找到 npm，请检查 Node.js 安装。
    pause
    exit /b 1
)
if not exist "%~dp0stock-analysis-web\node_modules\.bin\vite.cmd" (
    echo 前端依赖尚未安装，请先在 stock-analysis-web 目录运行 npm install。
    pause
    exit /b 1
)
if not exist "%~dp0stock-analysis-web\node_modules\.bin\tsc.cmd" (
    echo 前端 TypeScript 依赖缺失，请在 stock-analysis-web 目录重新运行 npm install。
    pause
    exit /b 1
)
pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\ensure-postgres.ps1"
if errorlevel 1 (
    pause
    exit /b 1
)
node -e "fetch('http://127.0.0.1:8000/health',{signal:AbortSignal.timeout(1500)}).then(function(r){process.exit(r.ok?0:1)}).catch(function(){process.exit(1)})"
if errorlevel 1 (
    start "FiReT 行情与新闻后端" /D "%~dp0back" cmd /k "call start_back.bat"
    set "backendAttempt=0"
    goto check_backend
)
goto start_front
:check_backend
node -e "fetch('http://127.0.0.1:8000/health',{signal:AbortSignal.timeout(1500)}).then(function(r){process.exit(r.ok?0:1)}).catch(function(){process.exit(1)})"
if not errorlevel 1 goto start_front
set /a backendAttempt+=1
if %backendAttempt% GEQ 180 (
    echo 后端服务未能在 3 分钟内就绪，请检查后端命令窗口。
    pause
    exit /b 1
)
timeout /t 1 /nobreak >nul
goto check_backend
:start_front
rem 启动入口同时带起分钟采集器，避免只有 API 运行而没有盘中采集。
pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0infra\start-market-collector.ps1"
if errorlevel 1 (
    echo 分钟行情采集器启动失败，请检查 back\var\logs 下的日志。
    pause
    exit /b 1
)
rem 后端健康检查通过后再调用前端脚本，避免页面先于 API 启动。
call "%~dp0stock-analysis-web\start_front.bat"
set "exitCode=%errorlevel%"
endlocal & exit /b %exitCode%

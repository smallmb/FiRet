@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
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
if not exist "node_modules\.bin\vite.cmd" (
    echo 前端依赖尚未安装，请先在此目录运行 npm install。
    pause
    exit /b 1
)
if not exist "node_modules\.bin\tsc.cmd" (
    echo TypeScript 依赖缺失，请在此目录重新运行 npm install。
    pause
    exit /b 1
)
set "attempt=0"
:check_server
node -e "fetch('http://127.0.0.1:5174/replica-routes.json',{signal:AbortSignal.timeout(1500)}).then(function(r){return r.text().then(function(s){process.exit(r.ok&&s.indexOf('/markets/china/')!==-1?0:1)})}).catch(function(){process.exit(1)})"
if not errorlevel 1 goto open_browser
if %attempt%==0 start "FiReT 前端服务" cmd /k "npm run dev -- --host 127.0.0.1 --port 5174 --strictPort"
set /a attempt+=1
if %attempt% GEQ 30 (
    echo 本地前端服务未能在 30 秒内就绪。
    echo 请检查前端命令窗口中的启动错误。
    pause
    exit /b 1
)
timeout /t 1 /nobreak >nul
goto check_server
:open_browser
start "" "http://127.0.0.1:5174/"
endlocal

@echo off
chcp 65001 >nul
setlocal
pushd "%~dp0"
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
"%~dp0.venv\Scripts\python.exe" -c "import akshare, apscheduler, alembic, psycopg, sqlalchemy, dotenv, exchange_calendars" >nul 2>nul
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
pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\infra\ensure-postgres.ps1"
if errorlevel 1 (
    pause
    popd
    endlocal & exit /b 1
)
"%~dp0.venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (
    echo PostgreSQL 迁移失败，请检查数据库地址、账号和权限。
    pause
    popd
    endlocal & exit /b 1
)
"%~dp0.venv\Scripts\python.exe" scripts\sync_market_data.py --schedule
set "exitCode=%errorlevel%"
if not "%exitCode%"=="0" pause
popd
endlocal & exit /b %exitCode%

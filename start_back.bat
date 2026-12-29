@echo off
chcp 65001 >nul
setlocal
if not exist "%~dp0back\start_back.bat" (
    echo 后端启动脚本不存在：%~dp0back\start_back.bat
    pause
    endlocal & exit /b 1
)
call "%~dp0back\start_back.bat"
set "exitCode=%errorlevel%"
endlocal & exit /b %exitCode%

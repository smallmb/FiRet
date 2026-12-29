@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Please initialize back\.venv first.
    exit /b 1
)
echo 新闻采集运行中：全局来源每 3 分钟，同花顺快讯增量轮询每 30 秒。关闭窗口可停止。
".venv\Scripts\python.exe" -u -m app.jobs.news_sync --schedule
endlocal

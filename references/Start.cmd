@echo off
rem 使用独立终端显示参考项目菜单
pwsh.exe -NoProfile -File "%~dp0Start.ps1" %*
if errorlevel 1 (
  pause
  exit /b 1
)

#requires -Version 7.0
# 本文件只在独立启动进程中运行，不读取主项目的密钥和数据库配置。
param([string]$Name, [switch]$Check, [switch]$InstallOnly)
$ErrorActionPreference = 'Stop'
$projects = Get-Content -Raw -LiteralPath "$PSScriptRoot/projects.json" | ConvertFrom-Json
if (!$Name) {
    for ($i=0; $i -lt $projects.Count; $i++) {
        Write-Host ("{0,2}  {1,-23} {2}" -f ($i+1),$projects[$i].name,$projects[$i].note)
    }
    $pick = [int](Read-Host '请输入项目序号')
    if ($pick -lt 1 -or $pick -gt $projects.Count) { throw '无效序号' }
    $Name = $projects[$pick-1].name
}
$app = $projects | Where-Object name -EQ $Name
if (!$app) { throw '没有此项目，请检查项目名称' }
$root = Join-Path $PSScriptRoot "sources/$($app.name)"
$work = Join-Path $root $app.work
$web = Join-Path $root $app.web
$port = $app.port
$api = $app.api
$python = "$work/.venv/Scripts/python.exe"
Push-Location -LiteralPath $work
try {
if (!(Test-Path -LiteralPath $app.entry)) { throw "缺少上游入口 $($app.entry)" }
if ($app.web -and !(Test-Path "$web/package.json")) { throw "缺少前端清单 $web" }
if ($Check) {
    $sha = git -C $root rev-parse HEAD
    if ($sha -ne $app.commit) { throw '版本和清单不一致，请重新检查启动命令' }
    Write-Host "$Name 源码与入口通过 $sha"
    return
}
$env:PYTHONUTF8 = '1'
# 多个演示共享下载缓存，慢速网络下为另一安装进程留足时间。
$env:UV_LOCK_TIMEOUT = '1200'
$env:HF_HUB_OFFLINE = '1'
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = 'false'
$env:NUXT_TELEMETRY_DISABLED = '1'
$env:VITE_API_TARGET = "http://127.0.0.1:$api"
$env:VITE_PORT = "$port"
if ($Name -ne 'TradingAgents-CN') {
    $env:API_HOST = '127.0.0.1'
    $env:API_PORT = "$api"
}
if ($Name -in 'AstraLedger-Research','valuecell') { $env:VITE_API_BASE_URL = "$env:VITE_API_TARGET/api/v1" }

function Invoke-Checked([string]$Program,[string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program 退出码 $LASTEXITCODE，当前目录 $PWD" }
}
function Install-Web([string]$Folder) {
    Push-Location -LiteralPath $Folder
    try {
        if (!(Test-Path node_modules)) {
            $method = if (Test-Path package-lock.json) {'ci'} else {'install'}
            Invoke-Checked npm.cmd @($method,'--no-audit','--no-fund')
        }
    } finally { Pop-Location }
}
function Confirm-Port([int]$Number) {
    if ($Number -and $Number -in [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port) {
        throw "端口 $Number 正被占用，未关闭任何现有进程。"
    }
}
function Require-Settings([string]$File,[string]$Example) {
    if (!(Test-Path -LiteralPath $File)) { throw "请按 $PWD/$Example 创建 $PWD/$File 。$($app.note)" }
}
Write-Host "$Name  $($app.note)"
# 本地社区版已构建前端，使用自带启动器托管数据库、页面和接口。
if ($Name -eq 'TradingAgents-CN' -and !$InstallOnly -and (Test-Path "$work/frontend/dist/index.html") -and (Test-Path $python)) {
    Require-Settings '.env' '.env.example'
    $env:FIRET_SKIP_STARTUP_SYNC = '1'
    $url = "http://127.0.0.1:$port"
    Write-Host "本机地址 $url"
    if ($port -in [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port) {
        $health = Invoke-WebRequest "$url/api/health" -TimeoutSec 5
        if ($health.StatusCode -eq 200) { Write-Host '服务已启动'; return }
        throw '服务端口被其他程序占用'
    }
    Invoke-Checked $python @('installer/run_server.py')
    return
}
if (!$InstallOnly) {
    Confirm-Port $port
    Confirm-Port $api
    switch ($Name) {
        'AstraLedger-Research' { Require-Settings '.env' 'env.example' }
        'TradingAgents-CN' { Require-Settings '.env' '.env.example' }
        'FinSage' { Require-Settings '.env' '.env.example' }
        'PokieTicker_A' { Require-Settings 'config.yml' 'config.yml.example' }
    }
}
# 在每个仓库内隔离依赖；有原生锁文件时优先使用上游工具。
if ($Name -in 'FinRobot','valuecell') {
    Invoke-Checked uv @('sync','--frozen','--python','3.12')
} elseif ($Name -notin 'StockAI','TradingAgents','shadcn-vue') {
    $version = if ($Name -in 'FinSage','TradingAgents-CN') {'3.11'} else {'3.12'}
    if (!(Test-Path $python)) { Invoke-Checked uv @('venv','--python',$version,'.venv') }
    $req = switch ($Name) {
        'AI-Trader' {'quant_backtest/requirements.txt'}
        'FlashQuant' {'requirements-server.txt'}
        'TradingAgents-CN' {'pyproject.toml'}
        default {'requirements.txt'}
    }
    $marker = ".venv/ready-$($app.commit)"
    if (!(Test-Path $marker)) {
        $spec = if ($Name -eq 'TradingAgents-CN') { @('-e','.') } else { @('-r',$req) }
        Invoke-Checked uv (@('pip','install','--python',$python) + $spec)
        New-Item -ItemType File $marker | Out-Null
    }
}
switch ($Name) {
    'shadcn-vue' { if (!(Test-Path node_modules)) { Invoke-Checked pnpm.cmd @('install','--frozen-lockfile') } }
    'StockAI' {
        $env:BUN_TARGET='bun-windows-x64'
        if (!(Test-Path node_modules)) { Invoke-Checked bun @('install') }
        if (!(Test-Path src-tauri/bin/stockai-backend-x86_64-pc-windows-msvc.exe)) { Invoke-Checked bun @('sidecar/build-script.ts') }
    }
    'TradingAgents' {
        Install-Web $root
        if (!(Test-Path dist/cli/main.js)) { Invoke-Checked npm.cmd @('run','build') }
    }
    'valuecell' {
        Push-Location $web
        try { if (!(Test-Path node_modules)) { Invoke-Checked bun @('install') } } finally { Pop-Location }
    }
    default { if ($app.web) { Install-Web $web } }
}
if ($Name -eq 'daily_stock_analysis' -and !(Test-Path static/index.html)) {
    Push-Location $web
    try { Invoke-Checked npm.cmd @('run','build') } finally { Pop-Location }
}
if ($InstallOnly) { return }
if ($port) { Write-Host "启动后访问 http://127.0.0.1:$port" }
switch ($Name) {
    'AI-Trader' { Invoke-Checked $python @('-m','streamlit','run','quant_backtest/ui/app.py','--server.headless=true','--server.address=127.0.0.1',"--server.port=$port"); return }
    'EventAlpha-LM' { Invoke-Checked $python @('-m','streamlit','run','app.py','--server.headless=true','--server.address=127.0.0.1',"--server.port=$port"); return }
    'FinSage' { Invoke-Checked $python @('main.py','--interactive','--no-rag'); return }
    'daily_stock_analysis' { Invoke-Checked $python @('main.py','--serve-only','--host','127.0.0.1','--port',"$port"); return }
    'FlashQuant' {
        if (Select-String -Path config.yaml -Pattern '^\s*backend:[^#]*finbert' -Quiet) { throw '请关闭本地模型后再启动' }
        Invoke-Checked $python @('news_aggregator/monitor.py','--once','--dry-run','--no-stock-impact','--no-boards')
        return
    }
    'TradingAgents' { Invoke-Checked node @('dist/cli/main.js'); return }
    'StockAI' { Invoke-Checked bun @('tauri','dev','--config',"$PSScriptRoot/stockai.windows.json"); return }
    'shadcn-vue' { Invoke-Checked pnpm.cmd @('--filter','v4','exec','nuxt','dev','--host','127.0.0.1','--port',"$port"); return }
}
# 双进程项目仅在本窗口生命期内管理自己创建的后端，绝不按端口杀进程。
$exe = $python
$module = if ($Name -eq 'PokieTicker_A') {'backend.api.main:app'} else {'app.main:app'}
$serverArgs = @('-m','uvicorn',$module,'--host','127.0.0.1','--port',"$api")
if ($Name -eq 'FinRobot') {
    $exe = "$work/.venv/Scripts/finrobot.exe"
    $serverArgs = @('serve','--host','127.0.0.1','--port',"$api")
}
if ($Name -eq 'valuecell') {
    Invoke-Checked $python @('valuecell/server/db/init_db.py')
    $serverArgs = @('-m','uvicorn','valuecell.server.main:app','--host','127.0.0.1','--port',"$api")
}
$log = "$PSScriptRoot/logs/$Name-server"
$server = Start-Process -FilePath $exe -ArgumentList $serverArgs -WorkingDirectory $work -PassThru -WindowStyle Hidden -RedirectStandardOutput "$log.log" -RedirectStandardError "$log.err"
try {
    for ($i=0; $i -lt 180; $i++) {
        if ($server.HasExited) { throw "服务退出，查看 $log.err" }
        if ($api -in [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners().Port) { break }
        Start-Sleep -Seconds 1
    }
    if ($i -eq 180) { throw "等待后端超时，查看 $log.err" }
    Set-Location $web
    if ($Name -eq 'valuecell') { Invoke-Checked bun @('run','dev','--host','127.0.0.1','--port',"$port") }
    else { Invoke-Checked npm.cmd @('run','dev','--','--host','127.0.0.1','--port',"$port",'--strictPort') }
} finally {
    if (!$server.HasExited) { $server.Kill($true) }
}
} finally { Pop-Location }

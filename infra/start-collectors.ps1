# Start independent collector roles; no implicit migration or legacy-state import.
param(
    [ValidateSet('stock','index','news','company','technical','news_archive','industry','delayed','fuyao')]
    [string[]]$Roles = @('stock','index','news','company','technical','news_archive','industry','delayed','fuyao'),
    [switch]$Plan,
    [switch]$Stop,
    [switch]$Recover
)
$ErrorActionPreference = 'Stop'
# Prevent NumPy/BLAS workers from exhausting a shared local machine.
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:NUMEXPR_NUM_THREADS = '1'

. (Join-Path $PSScriptRoot 'collector-control.ps1')
$roles = @($Roles | Select-Object -Unique)
if ($Plan) {
    foreach ($role in $roles) { Write-Output "$role : $($modules[$role])" }
    exit 0
}
if ($Stop -and !$PSBoundParameters.ContainsKey('Roles')) { throw '请指定要停用的采集角色' }
New-Item -ItemType Directory -Path $watchDir -Force | Out-Null
$gate = Enter-CollectorLock $controlLock
if (!$gate) { throw '采集器控制锁等待超时' }
$oldWatch = $env:FIRET_WATCH
try {
    if ($Stop) {
        foreach ($role in $roles) {
            # 先撤销期望状态，防止正在巡检的进程把人工停掉的角色拉起。
            Remove-Item -LiteralPath (Join-Path $watchDir "$role.enabled") -ErrorAction SilentlyContinue
            $group = @(Get-CollectorGroup (Get-CimInstance Win32_Process -Filter "Name='python.exe'") $role)
            Stop-CollectorGroup $group
            Write-Output "$role 已停用"
        }
        return
    }
    if ($Recover) {
        # 兼容原有队列 CLI 的 --stop 信号，不可在恢复进程时清除人工停用标记。
        foreach ($role in $roles) {
            if (Test-CollectorStopSignal $role) {
                Remove-Item -LiteralPath (Join-Path $watchDir "$role.enabled") -ErrorAction SilentlyContinue
            }
        }
        $roles = @($roles | Where-Object { Test-Path -LiteralPath (Join-Path $watchDir "$_.enabled") })
        if (!$roles.Count) { return }
    }
    if (-not (Test-Path -LiteralPath $python)) { throw 'Backend virtual environment missing.' }
    # RSSHub is a news-only dependency. Local service failure does not block other collectors,
    # and direct news sources continue independently.
    if ($roles -contains 'news') {
        & pwsh.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'start-rsshub.ps1')
        if ($LASTEXITCODE -ne 0) { Write-Warning 'RSSHub not ready; direct news collection and other roles continue.' }
    }

    $processes = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine })
    if (($roles -contains 'stock' -or $roles -contains 'index') -and
        ($processes | Where-Object { $_.CommandLine -match 'sync_market_data\.py|scripts\.sync_market_data|app\.collectors\.market\.scheduler' -and $_.CommandLine -match '--schedule' })) {
        throw 'Stop the legacy combined market collector before starting independent stock/index roles.'
    }
    if (($roles -contains 'company' -or $roles -contains 'technical') -and
        ($processes | Where-Object { $_.CommandLine -match 'scripts\.full_market_fundamentals|app\.collectors\.company\.legacy_worker|scripts\.run_fundamentals_queue' -and $_.CommandLine -match '--continuous' })) {
        throw 'Stop the legacy company/technical collector before switching.'
    }
    if (($roles -contains 'news') -and ($processes | Where-Object { $_.CommandLine -match 'app\.jobs\.news_sync' -and $_.CommandLine -match '--schedule' })) {
        throw 'Stop the legacy news collector first.'
    }
    Push-Location $back
    try {
        if ($roles -contains 'company' -or $roles -contains 'technical') {
            & $python -m app.entrypoints.workers.company --status
            if ($LASTEXITCODE -ne 0) { throw 'Apply the collector_task migration and import legacy state before starting queue workers.' }
        }
        $logs = Join-Path $back 'var\logs'
        New-Item -ItemType Directory -Path $logs -Force | Out-Null
        if ($roles -contains 'fuyao') {
            $dump=Join-Path $back 'var\fuyao-dumps\daily-k-10y.parquet'
            $runningDump=$processes | Where-Object { $_.CommandLine -match 'app\.collectors\.fuyao\.import_dump|app\.modules\.quotes\.bulk_import|app\.entrypoints\.workers\.bulk_dump' }
            if ((Test-Path -LiteralPath $dump) -and -not (Test-Path -LiteralPath ($dump+'.complete')) -and -not $runningDump) {
                $stamp=Get-Date -Format 'yyyyMMdd_HHmmss'
                $p=Start-Process -FilePath $python -ArgumentList @('-u','-m','app.entrypoints.workers.bulk_dump','var/fuyao-dumps/daily-k-10y.parquet') -WorkingDirectory $back -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs "fuyao-dump-$stamp.out.log") -RedirectStandardError (Join-Path $logs "fuyao-dump-$stamp.err.log")
                Write-Output "Fuyao historical dump checkpoint resume: PID $($p.Id)"
            }
        }
        foreach ($role in $roles) {
            $module = $modules[$role]
            $marker = Join-Path $watchDir "$role.enabled"
            $running = @(Get-CollectorGroup $processes $role)
            if ($Recover -and (Test-CollectorStalled $running $role)) {
                Stop-CollectorGroup $running
                $processes = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'")
                $running = @(Get-CollectorGroup $processes $role)
            }
            if ($running.Count) {
                if (!(Test-Path -LiteralPath $marker)) { Set-Content $marker 'adopted' }
                Write-Output "$role already running"
                continue
            }
            # 如果虚拟环境父进程被单独结束，防止留下的子进程与新实例重复采集。
            if ($processes | Where-Object {
                $_.CommandLine -match ('\s-m\s+' + [regex]::Escape($module) + '\s') -and
                $_.CommandLine -match '\s--(schedule|continuous)\b' -and
                $_.CommandLine -notmatch '\.venv\\Scripts\\python\.exe'
            }) { Write-Warning "$role 存在未托管实例，跳过启动"; continue }
            # 启动失败仍要保留期望运行状态，由巡检器限频重试。
            Set-Content $marker 'starting'
            $env:FIRET_WATCH = '1'
            $mode = if ($role -in @('company','technical')) { '--continuous' } else { '--schedule' }
            $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
            $argv=@('-u','-m',$module,$mode)
            if ($role -eq 'company') {
                # 公司资料接口由适配器逐接口限速，队列以一秒间隔尽快补齐积压。
                $argv+=@('--min-interval','1')
            }
            if ($role -eq 'technical') {$argv+=@('--min-interval','3')}
            $proc = Start-Process -FilePath $python -ArgumentList $argv -WorkingDirectory $back -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs "$role-$stamp.out.log") -RedirectStandardError (Join-Path $logs "$role-$stamp.err.log")
            Set-Content $marker $proc.Id
            Write-Output "$role process started: PID $($proc.Id)"
            Start-Sleep -Milliseconds 1200
        }
    } finally { Pop-Location }
} finally {
    $env:FIRET_WATCH = $oldWatch
    $gate.ReleaseMutex()
    $gate.Dispose()
    # 启动器可重复执行，巡检器通过独立互斥锁确保只有一份。
    if (!$Recover -and !$Stop -and (Get-ChildItem $watchDir -Filter '*.enabled')) {
        $script = Join-Path $PSScriptRoot 'watch-collectors.ps1'
        Start-Process -FilePath 'pwsh.exe' -WindowStyle Hidden -WorkingDirectory $back -ArgumentList @(
            '-NoProfile','-File',('"' + $script + '"'))
    }
}

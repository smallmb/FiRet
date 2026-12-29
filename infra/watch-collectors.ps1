# 独立于 API 的巡检循环，期望状态由启动器逐角色维护。
param([switch]$Once)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'collector-control.ps1')
$watch = Enter-CollectorLock $watchLock 0
if (!$watch) { return }
$state = @{}
$report = Join-Path $watchDir 'status.json'
try {
    do {
        try {
            $roles = @($modules.Keys | Where-Object { Test-Path (Join-Path $watchDir "$_.enabled") })
            foreach ($key in @($state.Keys)) {
                if ($key -notin $roles) { $state.Remove($key) }
            }
            $processes = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'")
            foreach ($role in $roles) {
                if (!$state.ContainsKey($role)) {
                    $state[$role] = @{ attempts=0; restarts=0; next=0; status='checking'; pids=@() }
                }
                $row = $state[$role]
                try {
                    $now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
                    $group = @(Get-CollectorGroup $processes $role)
                    $row.pids = @($group | ForEach-Object { $_.ProcessId })
                    if ($role -eq 'news' -and $now -ge $row.rssNextCheck) {
                        # 依赖单独恢复，新闻直连源不随 RSSHub 故障重启。端口冲突由原启动器检查。
                        $row.rssNextCheck = $now + 120
                        try {
                            $null = Invoke-WebRequest 'http://127.0.0.1:1200/health' -TimeoutSec 3
                            $row.rssHub = 'running'
                        } catch {
                            & pwsh.exe -NoProfile -File (Join-Path $PSScriptRoot 'start-rsshub.ps1') *> $null
                            $row.rssHub = if ($LASTEXITCODE -eq 0) { 'ready' } else { 'unavailable' }
                        }
                    }
                    $stalled = Test-CollectorStalled $group $role
                    if ($group.Count -and !$stalled) {
                        $row.status = 'running'
                        # 稳定运行十分钟后再重置退避，防止反复崩溃时密集拉起。
                        if (((Get-Date) - $group[0].CreationDate).TotalSeconds -gt 600) {
                            $row.attempts = 0
                            $row.next = 0
                        }
                        continue
                    }
                    $row.status = if ($stalled) { 'heartbeat_timeout' } else { 'missing' }
                    if ($now -lt $row.next) { continue }
                    $row.lastReason = $row.status
                    $row.attempts++
                    $row.next = $now + [math]::Min(900, 30 * [math]::Pow(2, [math]::Min(5, $row.attempts-1)))
                    # 在控制锁内再次核实心跳和停用标志，复用原启动参数与迁移检查。
                    & (Join-Path $PSScriptRoot 'start-collectors.ps1') -Roles $role -Recover | Out-Null
                    $new = @(Get-CollectorGroup (Get-CimInstance Win32_Process -Filter "Name='python.exe'") $role)
                    if ($new.Count -and $new[0].ProcessId -notin $row.pids) {
                        $row.restarts++
                        $row.lastRestart = [DateTimeOffset]::Now.ToString('o')
                        $row.status = 'restarted'
                        $row.pids = @($new | ForEach-Object { $_.ProcessId })
                    }
                } catch {
                    $row.status = 'error'
                    $row.lastError = $_.Exception.GetType().Name
                }
            }
            # 记录每次巡检时间，外部可以用该时间独立判断巡检进程自身是否停滞。
            $result = @{ checkedAt=[DateTimeOffset]::Now.ToString('o'); watchdog=$PID; roles=$state }
            $result | ConvertTo-Json -Depth 6 | Set-Content "$report.tmp"
            [IO.File]::Move("$report.tmp", $report, $true)
            if (!$roles.Count) { break }
        } catch {
            # 查询系统进程失败时跳过本轮，不能假定所有采集器都已退出。
            "$(Get-Date -Format o) $($_.Exception.GetType().Name)" | Set-Content (Join-Path $watchDir 'last-error.log') -ErrorAction SilentlyContinue
        }
        if (!$Once) { Start-Sleep -Seconds 30 }
    } while (!$Once)
} finally {
    $watch.ReleaseMutex()
    $watch.Dispose()
}

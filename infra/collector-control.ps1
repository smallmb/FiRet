$back = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\back'))
$python = Join-Path $back '.venv\Scripts\python.exe'
$legacyModules = @{
    stock = 'app.collectors.stock.collector'
    index = 'app.collectors.index.collector'
    news = 'app.collectors.news.collector'
    news_archive = 'app.collectors.news.archive'
    industry = 'app.collectors.industry.collector'
    delayed = 'app.collectors.stock.delayed_snapshot'
    fuyao = 'app.collectors.fuyao.collector'
    company = 'app.collectors.company.collector'
    technical = 'app.collectors.technical.collector'
}
$modules = @{
    stock = 'app.entrypoints.workers.stock'
    index = 'app.entrypoints.workers.index'
    news = 'app.entrypoints.workers.news'
    news_archive = 'app.entrypoints.workers.news_archive'
    industry = 'app.entrypoints.workers.industry'
    delayed = 'app.entrypoints.workers.delayed'
    fuyao = 'app.entrypoints.workers.fuyao'
    company = 'app.entrypoints.workers.company'
    technical = 'app.entrypoints.workers.technical'
}
# 每个工作目录使用独立的锁及期望状态，避免并发启动和跨项目误停。
$watchDir = Join-Path $back 'var\watch'
$projectId = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData(
    [Text.Encoding]::UTF8.GetBytes($back.ToLowerInvariant())))
$controlLock = "Local\FiReT-control-$projectId"
$watchLock = "Local\FiReT-watch-$projectId"

function Enter-CollectorLock([string]$Name, [int]$Timeout = 60000) {
    $gate = [Threading.Mutex]::new($false, $Name)
    try { if ($gate.WaitOne($Timeout)) { return $gate } }
    catch [Threading.AbandonedMutexException] { return $gate }
    $gate.Dispose()
}

function Get-CollectorGroup($Processes, [string]$Role) {
    # Windows 虚拟环境会产生父子两个 python.exe，只把本项目虚拟环境拉起的进程纳入托管。
    $pattern = '(?:^|\s)-m\s+(?:' + [regex]::Escape($modules[$Role]) + '|' +
        [regex]::Escape($legacyModules[$Role]) + ')(?=\s|$)'
    $matchesRole = @($Processes | Where-Object {
        $_.CommandLine -match $pattern -and $_.CommandLine -match '\s--(schedule|continuous)(?=\s|$)'
    })
    $parents = @($matchesRole | Where-Object {
        $_.CommandLine -match ('^"?' + [regex]::Escape($python) + '"?\s')
    })
    $children = @($matchesRole | Where-Object { $_.ParentProcessId -in $parents.ProcessId })
    # 子解释器优先，父进程随后会自动退出。
    @($children) + @($parents)
}

function Stop-CollectorGroup($Group) {
    foreach ($item in $Group) {
        $proc = Get-Process -Id $item.ProcessId -ErrorAction SilentlyContinue
        if (!$proc) { continue }
        if ([math]::Abs(($proc.StartTime - $item.CreationDate).TotalSeconds) -gt 1) {
            throw "进程身份已改变，取消停止 PID $($item.ProcessId)"
        }
        Stop-Process -InputObject $proc -ErrorAction SilentlyContinue
        if (!$proc.WaitForExit(5000)) { throw "等待进程退出超时 $($item.ProcessId)" }
    }
}

function Test-CollectorStalled($Group, [string]$Role) {
    # 仅对已启用心跳的调度器判断卡死，旧进程、队列任务和低频任务不会因日志安静被重启。
    if ($Role -notin @('index','stock','news','delayed','industry','news_archive')) { return $false }
    if ($Group.Count -ne 2) { return $false }
    $worker = $Group[0]
    $pulse = Get-Item -LiteralPath (Join-Path $watchDir "$($worker.ProcessId).pulse") -ErrorAction SilentlyContinue
    if ($pulse -and $pulse.LastWriteTime -ge $worker.CreationDate) {
        return ((Get-Date) - $pulse.LastWriteTime).TotalSeconds -gt 300
    }
    $managed = Get-Content (Join-Path $watchDir "$Role.enabled") -ErrorAction SilentlyContinue
    return ($managed -eq [string]$Group[-1].ProcessId -and ((Get-Date) - $worker.CreationDate).TotalSeconds -gt 300)
}

function Test-CollectorStopSignal([string]$Role) {
    if ($Role -notin @('company','technical')) { return $false }
    if (Test-Path -LiteralPath (Join-Path $back "var\collector_$Role.stop")) { return $true }
    return ($Role -eq 'company' -and (Test-Path -LiteralPath (Join-Path $back 'var\full_market_fundamentals.stop')))
}

# 仅测试进程匹配、心跳与人工停用判定，不启动或终止实际业务进程。
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'collector-control.ps1')
$temp = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))
$back = $temp.FullName
$watchDir = (New-Item -ItemType Directory -Path (Join-Path $back 'var\watch') -Force).FullName
$clock = (Get-Date).AddMinutes(-10)
$parent = [pscustomobject]@{ CommandLine = ('"' + $python + '" -u -m app.entrypoints.workers.index --schedule')
                              ProcessId = 11; ParentProcessId = 1; CreationDate = $clock }
$child = [pscustomobject]@{ CommandLine = 'python.exe -u -m app.entrypoints.workers.index --schedule'
                             ProcessId = 12; ParentProcessId = 11; CreationDate = $clock }
$other = [pscustomobject]@{ CommandLine = 'python.exe -u -m app.entrypoints.workers.index --schedule'
                             ProcessId = 14; ParentProcessId = 13; CreationDate = $clock }
try {
    $group = @(Get-CollectorGroup @($parent,$child,$other) 'index')
    if ($group.Count -ne 2 -or $group[0].ProcessId -ne 12) { throw '父子进程识别错误' }
    if (@(Get-CollectorGroup @($parent,$child) 'stock').Count) { throw '角色混淆' }
    if (Test-CollectorStalled $group 'index') { throw '误判未托管进程' }
    Set-Content "$watchDir/index.enabled" 11
    if (!(Test-CollectorStalled $group 'index')) { throw '缺失心跳未检测' }
    $pulse = New-Item -ItemType File -Path "$watchDir/12.pulse"
    if (Test-CollectorStalled $group 'index') { throw '误判新鲜心跳' }
    $pulse.LastWriteTime = (Get-Date).AddMinutes(-6)
    if (!(Test-CollectorStalled $group 'index')) { throw '超时心跳未检测' }
    Set-Content "$back/var/collector_company.stop" ''
    if (!(Test-CollectorStopSignal 'company') -or (Test-CollectorStopSignal 'technical')) {
        throw '队列停用信号未被正确隔离'
    }
    '巡检控制测试通过'
} finally {
    # 只清理本次创建的测试文件及空目录。
    foreach ($path in @("$watchDir/index.enabled","$watchDir/12.pulse","$back/var/collector_company.stop",
                        $watchDir,"$back/var",$back)) {
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
    }
}

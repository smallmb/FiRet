# Start the verified native service or reuse an existing loopback RSSHub. No Docker startup.
param([ValidateRange(1024,65535)][int]$Port=1200,[switch]$NativeOnly)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$runtime=Join-Path $root '.runtime\rsshub'
$node=Join-Path $runtime 'portable-node\bin\node.exe'
$runner=Join-Path $PSScriptRoot 'rsshub\local-server.mjs'
$logs=Join-Path $root 'back\var\logs'
function Test-Native {
 try { $r=Invoke-RestMethod "http://127.0.0.1:$Port/health" -TimeoutSec 2 -ErrorAction Stop; return $r.service -eq 'firet-rsshub-native' } catch {return $false}
}
if (Test-Native) {Write-Output 'Native RSSHub already running';exit 0}
$occupied=Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
if ($occupied) {
 if ($NativeOnly) {throw "Port $Port occupied by another service"}
 try {
  $r=Invoke-WebRequest "http://127.0.0.1:$Port/" -TimeoutSec 3 -ErrorAction Stop
  if ($r.StatusCode -eq 200 -and $r.Content -match 'RSSHub') {Write-Output 'Existing RSSHub reused; native migration not activated';exit 0}
 } catch {}
 throw "Port $Port occupied; refusing to start another service"
}
if (-not (Test-Path $node) -or -not (Test-Path (Join-Path $runtime 'node_modules\rsshub\package.json'))) {
 throw 'Native RSSHub is not installed; run infra/rsshub/install.ps1 first'
}
if ($Port -eq 1200 -and -not (Test-Path (Join-Path $runtime 'verified-native'))) {
 throw 'Native RSSHub has not passed feed verification on port 1201'
}
New-Item -ItemType Directory -Force $logs | Out-Null
$env:FIRET_RSSHUB_RUNTIME=$runtime
$env:PORT="$Port"
$env:NODE_ENV='production'
$env:CACHE_TYPE='memory'
$env:LISTEN_INADDR_ANY='0'
$env:CACHE_EXPIRE='60'
$env:TZ='Asia/Shanghai'
# Optional proxy is local config only; do not log or invent its address.
$proxyConfig=Join-Path $runtime 'proxy-uri.txt'
if (Test-Path $proxyConfig) {
 $proxy=(Get-Content $proxyConfig -Raw).Trim()
 if ($proxy -and $proxy -notmatch '^https?://[^\s]+$') {throw 'Invalid RSSHub proxy URI'}
 $env:PROXY_URI=$proxy
}
$stamp=Get-Date -Format yyyyMMdd-HHmmss
$process=Start-Process -FilePath $node -ArgumentList @('--max-old-space-size=384',('"' + $runner + '"')) -WorkingDirectory $runtime -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $logs "rsshub-native-$stamp.out.log") -RedirectStandardError (Join-Path $logs "rsshub-native-$stamp.err.log")
for($i=0;$i -lt 20;$i++){
 Start-Sleep -Seconds 1
 if (Test-Native) {Write-Output "Native RSSHub ready: PID $($process.Id), port $Port";exit 0}
 if ($process.HasExited) {throw "Native RSSHub exited; inspect rsshub-native-$stamp.err.log"}
}
# Kill only the process created by this invocation.
if(-not $process.HasExited){Stop-Process -Id $process.Id -Force}
throw 'Native RSSHub health check timed out'

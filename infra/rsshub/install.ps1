# Explicit installation only. Never download dependencies as a side effect of project startup.
$ErrorActionPreference = 'Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$runtime=Join-Path $root '.runtime\rsshub'
New-Item -ItemType Directory -Force $runtime | Out-Null
$node=Join-Path $runtime 'portable-node\bin\node.exe'
Push-Location $runtime
try {
 if (-not (Test-Path $node)) {
  & npm.cmd pack node-win-x64@26.13.1 --silent --fetch-timeout=45000 --fetch-retries=1
  if ($LASTEXITCODE) {throw 'Portable Node download failed'}
  $archive=Join-Path $runtime 'node-win-x64-26.13.1.tgz'
  $sha=[Security.Cryptography.SHA512]::Create()
  $stream=[IO.File]::OpenRead($archive)
  try {$hash=[Convert]::ToBase64String($sha.ComputeHash($stream))} finally {$stream.Dispose();$sha.Dispose()}
  if ($hash -ne 'c3vBmOJ1N9GrXCyLOzrcib8+IGKjhj/XH1bYwG0Kh/n4xcrya7XCO5BjHfu8DNyO5AmCuSL3PI+qGWJtmaRfuw==') {throw 'Portable Node integrity check failed'}
  New-Item -ItemType Directory -Force (Join-Path $runtime 'portable-node') | Out-Null
  & tar.exe -xf $archive -C (Join-Path $runtime 'portable-node') --strip-components 1
  if ($LASTEXITCODE) {throw 'Portable Node extract failed'}
 }
 $version=& $node --version
 if ($version -ne 'v26.13.1') {throw 'Unexpected portable Node version'}
 $npm=(Get-Command npm.cmd -ErrorAction Stop).Source
 $cli=Join-Path (Split-Path $npm) 'node_modules\npm\bin\npm-cli.js'
 if (-not (Test-Path $cli)) {throw 'npm CLI not found in installed Node distribution'}
 Copy-Item (Join-Path $PSScriptRoot 'package.json') (Join-Path $runtime 'package.json') -Force
 $env:PATH=(Split-Path $node)+';'+$env:PATH
 $env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD='1'
 $env:PUPPETEER_SKIP_DOWNLOAD='true'
 $env:NODE_OPTIONS='--max-old-space-size=512'
 if (Test-Path (Join-Path $PSScriptRoot 'package-lock.json')) {
   Copy-Item (Join-Path $PSScriptRoot 'package-lock.json') (Join-Path $runtime 'package-lock.json') -Force
   & $node $cli ci --omit=dev --no-audit --no-fund --fetch-timeout=30000 --fetch-retries=1
 } else {
   & $node $cli install --omit=dev --no-audit --no-fund --fetch-timeout=30000 --fetch-retries=1
 }
 if ($LASTEXITCODE) {throw 'RSSHub installation failed'}
 Write-Output 'Native RSSHub package installed. Run start-rsshub.ps1 -Port 1201 for validation.'
} finally {Pop-Location}

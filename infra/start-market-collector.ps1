# Compatibility startup entry: use the independent collector topology.
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'start-collectors.ps1')
if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

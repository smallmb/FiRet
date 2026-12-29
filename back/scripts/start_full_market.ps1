# Start the full-market non-AI fundamental crawler in a separate Windows process.
$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$python = Join-Path $project '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "Missing Python virtual environment: $python" }
$prior = Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match 'scripts\.full_market_fundamentals' -and $_.CommandLine -match '--continuous' }
if ($prior) {
    Write-Output "Already running, PID=$($prior[0].ProcessId)"
    exit 0
}
$logDir = Join-Path $project 'var\logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$stdout = Join-Path $logDir ("full_market_daemon_" + $stamp + ".out.log")
$stderr = Join-Path $logDir ("full_market_daemon_" + $stamp + ".err.log")
$env:PYTHONIOENCODING = 'utf-8'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:NUMEXPR_NUM_THREADS = '1'
$p = Start-Process -FilePath $python -ArgumentList @(
    '-u','-m','scripts.full_market_fundamentals',
    '--continuous','--min-interval','3',
    '--max-attempts','4','--refresh-days','30',
    '--circuit-breaker','10','--cooldown-seconds','900'
) -WorkingDirectory $project -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
Write-Output "Started crawler process PID=$($p.Id)"
Write-Output "Standard output: $stdout"
Write-Output "Standard error: $stderr"

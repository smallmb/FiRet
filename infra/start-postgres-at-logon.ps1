# 仅启动本地 PostgreSQL，不启动 FiReT 前端或后端项目。
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$RuntimeRoot = Join-Path $ProjectRoot ".runtime\postgresql"
$BinaryDirectory = Join-Path $RuntimeRoot "17.11-5\pgsql\bin"
$DataDirectory = Join-Path $RuntimeRoot "data"
$PgCtl = Join-Path $BinaryDirectory "pg_ctl.exe"
$PgIsReady = Join-Path $BinaryDirectory "pg_isready.exe"
$ServerLog = Join-Path $RuntimeRoot "postgresql.log"
$TaskLog = Join-Path $RuntimeRoot "postgresql-autostart.log"
$DatabaseHost = "127.0.0.1"
$DatabasePort = 5432

function Write-TaskLog {
    param([string]$Message)

    # 将启动状态记录到独立日志，方便排查登录后未能启动的情况。
    Add-Content -LiteralPath $TaskLog -Encoding UTF8 -Value "$(Get-Date -Format o) $Message"
}

try {
    if (-not (Test-Path -LiteralPath (Join-Path $DataDirectory "PG_VERSION"))) {
        throw "PostgreSQL 数据目录不存在或未初始化：$DataDirectory"
    }
    if (-not (Test-Path -LiteralPath $PgCtl) -or -not (Test-Path -LiteralPath $PgIsReady)) {
        throw "PostgreSQL 启动程序不完整：$BinaryDirectory"
    }

    # 端口已可用时直接结束，避免重复启动数据库进程。
    & $PgIsReady -h $DatabaseHost -p $DatabasePort -t 2 *> $null
    if ($LASTEXITCODE -eq 0) {
        Write-TaskLog "PostgreSQL 已在 $DatabaseHost`:$DatabasePort 运行，无需重复启动。"
        exit 0
    }

    # 如果实例正在启动，则等待它就绪，不并行创建第二个实例。
    & $PgCtl status -D $DataDirectory *> $null
    if ($LASTEXITCODE -eq 0) {
        for ($Attempt = 0; $Attempt -lt 30; $Attempt++) {
            Start-Sleep -Seconds 1
            & $PgIsReady -h $DatabaseHost -p $DatabasePort -t 1 *> $null
            if ($LASTEXITCODE -eq 0) {
                Write-TaskLog "PostgreSQL 实例已就绪：$DatabaseHost`:$DatabasePort。"
                exit 0
            }
        }
        throw "PostgreSQL 进程存在，但 $DatabaseHost`:$DatabasePort 未就绪。"
    }

    # 以项目现有数据目录启动数据库，并让 pg_ctl 输出直接继承任务宿主，避免捕获后台进程继承的输出管道。
    Write-TaskLog "正在启动 PostgreSQL：$DatabaseHost`:$DatabasePort。"
    & $PgCtl -D $DataDirectory -l $ServerLog -o "-h $DatabaseHost -p $DatabasePort" -w start
    $StartExitCode = $LASTEXITCODE
    if ($StartExitCode -ne 0) {
        throw "pg_ctl 启动失败，退出码：$StartExitCode。"
    }
    Write-TaskLog "pg_ctl 已返回成功，正在检查 PostgreSQL 连接。"

    for ($Attempt = 0; $Attempt -lt 30; $Attempt++) {
        & $PgIsReady -h $DatabaseHost -p $DatabasePort -t 1 *> $null
        if ($LASTEXITCODE -eq 0) {
            Write-TaskLog "PostgreSQL 已独立启动：$DatabaseHost`:$DatabasePort。"
            exit 0
        }
        Start-Sleep -Seconds 1
    }

    throw "PostgreSQL 未能在 30 秒内就绪，请检查日志：$ServerLog"
}
catch {
    Write-TaskLog "PostgreSQL 自动启动失败：$($_.Exception.Message)"
    exit 1
}

param(
    [switch]$SkipDatabaseSetup
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendDirectory = Join-Path $ProjectRoot "back"
$EnvironmentFile = Join-Path $BackendDirectory ".env"
$ExampleEnvironmentFile = Join-Path $BackendDirectory ".env.example"
$RuntimeRoot = Join-Path $ProjectRoot ".runtime\postgresql"
$DownloadDirectory = Join-Path $env:LOCALAPPDATA "FiReT\PostgreSQL\downloads"
$BinaryDirectory = Join-Path $RuntimeRoot "17.11-5\pgsql"
$DataDirectory = Join-Path $RuntimeRoot "data"
$AdminPasswordFile = Join-Path $RuntimeRoot "postgres-admin-password.txt"
$ServerLog = Join-Path $RuntimeRoot "postgresql.log"
$ArchiveName = "postgresql-17.11-5-windows-x64-binaries.zip"
$ArchivePath = Join-Path $DownloadDirectory $ArchiveName
$PartialArchivePath = "$ArchivePath.download"
$ArchiveUrl = "https://get.enterprisedb.com/postgresql/$ArchiveName"
$ChecksumUrl = "$ArchiveUrl.sha256"

function Test-TcpPort {
    param(
        [string]$ServerHost,
        [int]$ServerPort
    )

    $Client = [System.Net.Sockets.TcpClient]::new()
    try {
        $PendingConnection = $Client.BeginConnect($ServerHost, $ServerPort, $null, $null)
        if (-not $PendingConnection.AsyncWaitHandle.WaitOne(1200)) {
            return $false
        }
        $Client.EndConnect($PendingConnection)
        return $true
    }
    catch {
        return $false
    }
    finally {
        $Client.Dispose()
    }
}

function Get-DatabaseSettings {
    if (-not (Test-Path -LiteralPath $EnvironmentFile)) {
        if (-not (Test-Path -LiteralPath $ExampleEnvironmentFile)) {
            throw "找不到后端环境模板：$ExampleEnvironmentFile"
        }
        Copy-Item -LiteralPath $ExampleEnvironmentFile -Destination $EnvironmentFile
        Write-Host "已从模板创建 back\.env。"
    }

    $DatabaseLine = Get-Content -LiteralPath $EnvironmentFile -Encoding UTF8 |
        Where-Object { $_ -match '^\s*DATABASE_URL\s*=' } |
        Select-Object -Last 1
    if (-not $DatabaseLine) {
        throw "back\.env 中缺少 DATABASE_URL。"
    }

    $DatabaseUrl = ($DatabaseLine -split "=", 2)[1].Trim().Trim('"').Trim("'")
    $Pattern = '^postgres(?:ql)?(?:\+[^:]+)?://(?<user>[^:/?#]+):(?<password>[^@/]*)@(?<host>[^:/?#]+)(?::(?<port>\d+))?/(?<database>[^?#]+)'
    $Match = [regex]::Match($DatabaseUrl, $Pattern)
    if (-not $Match.Success) {
        throw "DATABASE_URL 需要使用带账号、端口和数据库名的 PostgreSQL URL。"
    }

    $DatabasePort = 5432
    if ($Match.Groups["port"].Success) {
        $DatabasePort = [int]$Match.Groups["port"].Value
    }
    $DatabaseUser = [Uri]::UnescapeDataString($Match.Groups["user"].Value)
    $DatabasePassword = [Uri]::UnescapeDataString($Match.Groups["password"].Value)
    $DatabaseName = [Uri]::UnescapeDataString($Match.Groups["database"].Value)
    $DatabaseHost = $Match.Groups["host"].Value

    if ($DatabasePort -lt 1 -or $DatabasePort -gt 65535) {
        throw "DATABASE_URL 中的端口无效。"
    }
    if ($DatabaseUser -notmatch '^[A-Za-z_][A-Za-z0-9_$]*$' -or $DatabaseName -notmatch '^[A-Za-z_][A-Za-z0-9_$]*$') {
        throw "数据库名和用户名只能包含 ASCII 字母、数字、下划线或美元符号，且不能以数字开头。"
    }

    return [pscustomobject]@{
        Host = $DatabaseHost
        Port = $DatabasePort
        User = $DatabaseUser
        Password = $DatabasePassword
        Name = $DatabaseName
    }
}

function Install-PortablePostgres {
    New-Item -ItemType Directory -Path $DownloadDirectory -Force | Out-Null
    New-Item -ItemType Directory -Path $BinaryDirectory -Force | Out-Null

    $RequiredFiles = @(
        (Join-Path $BinaryDirectory "bin\initdb.exe"),
        (Join-Path $BinaryDirectory "bin\pg_ctl.exe"),
        (Join-Path $BinaryDirectory "bin\pg_isready.exe"),
        (Join-Path $BinaryDirectory "bin\psql.exe"),
        (Join-Path $BinaryDirectory "bin\postgres.exe"),
        (Join-Path $BinaryDirectory "share\postgres.bki")
    )
    if (($RequiredFiles | Where-Object { -not (Test-Path -LiteralPath $_) }).Count -eq 0) {
        return
    }

    $ChecksumResponse = Invoke-WebRequest -Uri $ChecksumUrl -TimeoutSec 30
    $ExpectedChecksum = [regex]::Match($ChecksumResponse.Content, '(?i)\b[0-9a-f]{64}\b').Value.ToLowerInvariant()
    if (-not $ExpectedChecksum) {
        throw "无法读取 PostgreSQL 安装包的官方 SHA-256 校验值。"
    }

    $ArchiveVerified = $false
    if (Test-Path -LiteralPath $ArchivePath) {
        $CurrentChecksum = (Get-FileHash -LiteralPath $ArchivePath -Algorithm SHA256).Hash.ToLowerInvariant()
        $ArchiveVerified = $CurrentChecksum -eq $ExpectedChecksum
    }
    if (-not $ArchiveVerified) {
        Write-Host "正在从 EDB 官方下载 PostgreSQL 17.11 Windows x64 二进制包。"
        & curl.exe --fail --location --retry 3 --output $PartialArchivePath $ArchiveUrl
        if ($LASTEXITCODE -ne 0) {
            throw "PostgreSQL 下载失败，curl 退出码：$LASTEXITCODE"
        }

        $DownloadedChecksum = (Get-FileHash -LiteralPath $PartialArchivePath -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($DownloadedChecksum -ne $ExpectedChecksum) {
            throw "PostgreSQL 安装包 SHA-256 校验失败，未解压该文件。"
        }
        Move-Item -LiteralPath $PartialArchivePath -Destination $ArchivePath -Force
    }

    $VerifiedChecksum = (Get-FileHash -LiteralPath $ArchivePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($VerifiedChecksum -ne $ExpectedChecksum) {
        throw "PostgreSQL 安装包 SHA-256 校验失败，未解压该文件。"
    }

    Write-Host "安装包校验通过，正在解压 PostgreSQL 服务端文件。"
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $Archive = [System.IO.Compression.ZipFile]::OpenRead($ArchivePath)
    try {
        foreach ($Entry in $Archive.Entries) {
            if ($Entry.FullName -notmatch '^pgsql/(bin|lib|share)/' -or [string]::IsNullOrEmpty($Entry.Name)) {
                continue
            }

            $RelativePath = $Entry.FullName.Replace('/', '\')
            if ($RelativePath -match '(^|\\)\.\.(\\|$)') {
                throw "安装包中包含无效路径。"
            }

            $DestinationPath = Join-Path $RuntimeRoot "17.11-5\$RelativePath"
            $DestinationParent = Split-Path -Parent $DestinationPath
            New-Item -ItemType Directory -Path $DestinationParent -Force | Out-Null
            $InputStream = $Entry.Open()
            try {
                $OutputStream = [System.IO.File]::Open($DestinationPath, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write, [System.IO.FileShare]::None)
                try {
                    $InputStream.CopyTo($OutputStream)
                }
                finally {
                    $OutputStream.Dispose()
                }
            }
            finally {
                $InputStream.Dispose()
            }
        }
    }
    finally {
        $Archive.Dispose()
    }

    $MissingFiles = @($RequiredFiles | Where-Object { -not (Test-Path -LiteralPath $_) })
    if ($MissingFiles.Count -gt 0) {
        throw "PostgreSQL 解压不完整：$($MissingFiles -join ', ')"
    }
}

function Invoke-PostgresCommand {
    param(
        [string]$Executable,
        [string[]]$Arguments
    )

    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "PostgreSQL 命令执行失败：$(Split-Path -Leaf $Executable)"
    }
}

try {
    $Settings = Get-DatabaseSettings
    $IsLoopbackHost = $Settings.Host -in @("127.0.0.1", "localhost", "::1")

    if (Test-TcpPort -ServerHost $Settings.Host -ServerPort $Settings.Port) {
        Write-Host "PostgreSQL 已在 $($Settings.Host):$($Settings.Port) 监听。"
        exit 0
    }
    if (-not $IsLoopbackHost) {
        throw "配置的 PostgreSQL 地址不可连接；自动启动只支持本机回环地址。"
    }

    Install-PortablePostgres
    $InitDb = Join-Path $BinaryDirectory "bin\initdb.exe"
    $PgCtl = Join-Path $BinaryDirectory "bin\pg_ctl.exe"
    $PgIsReady = Join-Path $BinaryDirectory "bin\pg_isready.exe"
    $Psql = Join-Path $BinaryDirectory "bin\psql.exe"
    $CreateDb = Join-Path $BinaryDirectory "bin\createdb.exe"

    New-Item -ItemType Directory -Path $RuntimeRoot -Force | Out-Null
    if (-not (Test-Path -LiteralPath (Join-Path $DataDirectory "PG_VERSION"))) {
        if (Test-Path -LiteralPath $DataDirectory) {
            $ExistingData = @(Get-ChildItem -LiteralPath $DataDirectory -Force)
            if ($ExistingData.Count -gt 0) {
                $BackupName = "data-incomplete-$((Get-Date).ToString('yyyyMMdd-HHmmss'))"
                Move-Item -LiteralPath $DataDirectory -Destination (Join-Path $RuntimeRoot $BackupName)
            }
        }

        New-Item -ItemType Directory -Path $DataDirectory -Force | Out-Null
        if (-not (Test-Path -LiteralPath $AdminPasswordFile)) {
            $RandomBytes = New-Object byte[] 32
            $RandomGenerator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
            try {
                $RandomGenerator.GetBytes($RandomBytes)
            }
            finally {
                $RandomGenerator.Dispose()
            }
            $AdminPassword = [Convert]::ToBase64String($RandomBytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
            [System.IO.File]::WriteAllText($AdminPasswordFile, "$AdminPassword`n", [System.Text.Encoding]::ASCII)
        }

        Write-Host "正在为当前 Windows 用户初始化 PostgreSQL 数据目录。"
        Invoke-PostgresCommand -Executable $InitDb -Arguments @(
            "-D", $DataDirectory,
            "-U", "postgres",
            "--pwfile=$AdminPasswordFile",
            "--auth-local=scram-sha-256",
            "--auth-host=scram-sha-256",
            "--encoding=UTF8",
            "--no-locale"
        )

        $ConfigPath = Join-Path $DataDirectory "postgresql.conf"
        [System.IO.File]::AppendAllText($ConfigPath, "`r`nlisten_addresses = '127.0.0.1'`r`nport = $($Settings.Port)`r`npassword_encryption = 'scram-sha-256'`r`n", [System.Text.Encoding]::ASCII)
    }

    if (-not (Test-TcpPort -ServerHost $Settings.Host -ServerPort $Settings.Port)) {
        Write-Host "正在启动 PostgreSQL 用户目录实例。"
        Invoke-PostgresCommand -Executable $PgCtl -Arguments @(
            "-D", $DataDirectory,
            "-l", $ServerLog,
            "-o", "-h 127.0.0.1 -p $($Settings.Port)",
            "-w", "start"
        )
    }

    $DatabaseReady = $false
    for ($Attempt = 0; $Attempt -lt 30; $Attempt++) {
        & $PgIsReady -h $Settings.Host -p $Settings.Port -t 1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            $DatabaseReady = $true
            break
        }
        Start-Sleep -Seconds 1
    }
    if (-not $DatabaseReady) {
        throw "PostgreSQL 未能在 30 秒内就绪；日志位于 $ServerLog"
    }

    if ((Test-Path -LiteralPath $AdminPasswordFile) -and -not $SkipDatabaseSetup) {
        $AdminPassword = (Get-Content -LiteralPath $AdminPasswordFile -Raw -Encoding ASCII).Trim()
        $PreviousPassword = $env:PGPASSWORD
        $env:PGPASSWORD = $AdminPassword
        try {
            if ($Settings.User -ne "postgres") {
                $QuotedPassword = $Settings.Password.Replace("'", "''")
                $RoleSql = "DO `$block`$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '$($Settings.User)') THEN CREATE ROLE `"$($Settings.User)`" LOGIN PASSWORD '$QuotedPassword'; ELSE ALTER ROLE `"$($Settings.User)`" WITH LOGIN PASSWORD '$QuotedPassword'; END IF; END `$block`$;"
                Invoke-PostgresCommand -Executable $Psql -Arguments @(
                    "-X", "-w", "-h", $Settings.Host, "-p", "$($Settings.Port)",
                    "-U", "postgres", "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-c", $RoleSql
                ) | Out-Null
            }

            $DatabaseExists = & $Psql -X -w -h $Settings.Host -p $Settings.Port -U postgres -d postgres -tA -c "SELECT 1 FROM pg_database WHERE datname = '$($Settings.Name)';"
            if ($LASTEXITCODE -ne 0) {
                throw "无法查询本地 PostgreSQL 数据库。"
            }
            if (-not ($DatabaseExists -join "").Trim()) {
                Invoke-PostgresCommand -Executable $CreateDb -Arguments @(
                    "-h", $Settings.Host, "-p", "$($Settings.Port)", "-U", "postgres",
                    "-O", $Settings.User, $Settings.Name
                ) | Out-Null
            }

            $DatabaseIdentifier = '"' + $Settings.Name.Replace('"', '""') + '"'
            $UserIdentifier = '"' + $Settings.User.Replace('"', '""') + '"'
            Invoke-PostgresCommand -Executable $Psql -Arguments @(
                "-X", "-w", "-h", $Settings.Host, "-p", "$($Settings.Port)",
                "-U", "postgres", "-d", "postgres", "-v", "ON_ERROR_STOP=1",
                "-c", "ALTER DATABASE $DatabaseIdentifier OWNER TO $UserIdentifier;"
            ) | Out-Null
        }
        finally {
            $env:PGPASSWORD = $PreviousPassword
        }
    }

    if ($Settings.User -ne "postgres" -and (Test-Path -LiteralPath $AdminPasswordFile)) {
        $PreviousPassword = $env:PGPASSWORD
        $env:PGPASSWORD = $Settings.Password
        try {
            Invoke-PostgresCommand -Executable $Psql -Arguments @(
                "-X", "-w", "-h", $Settings.Host, "-p", "$($Settings.Port)",
                "-U", $Settings.User, "-d", $Settings.Name, "-tA", "-c", "SELECT 1;"
            ) | Out-Null
        }
        finally {
            $env:PGPASSWORD = $PreviousPassword
        }
    }

    Write-Host "PostgreSQL 已就绪：$($Settings.Host):$($Settings.Port)/$($Settings.Name)"
}
catch {
    Write-Error $_.Exception.Message
    exit 1
}

param(
    [int]$Port = 16768,
    [int]$WorldPort = 16769,
    [int]$FilePort = 21238,
    [switch]$NoPause
)

$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'server-common.ps1')
Set-Location -LiteralPath $script:ServerRoot

$issues = @()
$warnings = @()

Write-Banner
Write-Host '正在检查这台电脑能不能运行服务端……' -ForegroundColor Gray

Write-Step '1. Windows 和 PowerShell'
try {
    $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
    Write-Ok "$($os.Caption)（$($os.OSArchitecture)）"
} catch {
    Write-Warn '无法读取 Windows 版本信息，但可以继续。'
}
Write-Info "PowerShell $($PSVersionTable.PSVersion)"

Write-Step '2. Python 运行环境'
$python = Find-PythonRuntime
if ($python.Ok) {
    Write-Ok "Python $($python.Version)（$($python.Bits) 位）"
    Write-Info $python.Exe
} else {
    Write-Err $python.Reason
    $issues += 'Python 3.10+ 64 位未安装或未加入 PATH'
    Show-PythonHelp
}

Write-Step '3. 服务端文件'
$missing = @(Get-MissingServerFiles)
if ($missing.Count -eq 0) {
    Write-Ok '核心文件齐全'
} else {
    Write-Err '缺少以下文件：'
    foreach ($item in $missing) { Write-Info "- $item" }
    $issues += '服务端文件不完整'
}

Write-Step '4. 游戏客户端'
$client = Find-ClientDirectory
if ($client) {
    Write-Ok "找到客户端：$client"
    $pakCount = @(Get-ChildItem -LiteralPath $client -Filter '*.pak' -File -ErrorAction SilentlyContinue).Count
    Write-Info "PAK 文件：$pakCount 个"
    $serverXml = Join-Path $client 'server.xml'
    if (Test-Path -LiteralPath $serverXml -PathType Leaf) {
        $xml = Get-Content -LiteralPath $serverXml -Raw -Encoding UTF8 -ErrorAction SilentlyContinue
        if ($xml -match 'ip\s*=\s*"127\.0\.0\.1"' -and $xml -match 'port\s*=\s*"16768"') {
            Write-Ok 'server.xml 指向 127.0.0.1:16768'
        } else {
            Write-Warn 'server.xml 看起来不是指向 127.0.0.1:16768，请按手册检查。'
            $warnings += '客户端 server.xml 地址可能不对'
        }
    } else {
        Write-Warn '客户端里没有 server.xml，可能无法连接服务端。'
        $warnings += '客户端缺少 server.xml'
    }
} else {
    Write-Warn '没有找到客户端。服务端可以单独启动，但无法进入游戏。'
    Write-Info '把客户端文件夹改名为 Client，放在服务端旁边。'
    $warnings += '未找到客户端'
}

Write-Step '5. 存档数据库'
$dbPath = Join-Path $script:ServerRoot 'data\cuentas.db'
if ($python.Ok) {
    $counts = Get-DatabaseCounts $python.Exe $dbPath
    if ($counts) {
        Write-Ok "数据库可读：账号 $($counts.Accounts) 个，角色 $($counts.Characters) 个"
        if ($counts.Accounts -gt 0 -or $counts.Characters -gt 0) {
            Write-Warn '这个存档里已经有账号或角色。如果要给别人全新的存档，请不要复制 data 文件夹。'
            $warnings += '存档不是全新状态'
        } else {
            Write-Ok '存档是全新的，没有任何旧账号或角色'
        }
    } else {
        Write-Err 'data\cuentas.db 无法读取。'
        $issues += '账号数据库损坏或缺失'
    }
} else {
    Write-Warn 'Python 不可用，跳过数据库检查。'
}

$backups = Join-Path $script:ServerRoot 'data\backups'
if (Test-Path -LiteralPath $backups -PathType Container) {
    $backupCount = @(Get-ChildItem -LiteralPath $backups -File -ErrorAction SilentlyContinue).Count
    Write-Info "自动备份文件：$backupCount 个（目录：$backups）"
} else {
    Write-Warn '没有 data\backups 文件夹。第一次保存时会自动创建。'
}

Write-Step '6. 磁盘和写入权限'
$freeGB = Get-FreeSpaceGB
if ($freeGB -lt 1) {
    Write-Err "磁盘剩余空间只有 $freeGB GB，至少需要 1 GB。"
    $issues += '磁盘空间不足'
} elseif ($freeGB -lt 2) {
    Write-Warn "磁盘剩余空间 $freeGB GB，建议至少保留 2 GB。"
    $warnings += '磁盘空间偏少'
} else {
    Write-Ok "磁盘剩余空间 $freeGB GB"
}

$dataWritable = Test-WriteAccess (Join-Path $script:ServerRoot 'data')
$logsWritable = Test-WriteAccess (Join-Path $script:ServerRoot 'logs')
if ($dataWritable) {
    Write-Ok 'data 文件夹可写'
} else {
    Write-Err 'data 文件夹不能写入。'
    $issues += 'data 文件夹不可写'
}
if ($logsWritable) {
    Write-Ok 'logs 文件夹可写'
} else {
    Write-Err 'logs 文件夹不能写入。'
    $issues += 'logs 文件夹不可写'
}

Write-Step '7. 端口'
$serverProcesses = @(Get-ServerProcesses)
$serverIds = @($serverProcesses | ForEach-Object { [int]$_.ProcessId })
if ($serverProcesses.Count -gt 0) {
    Write-Ok "服务端正在运行（PID $($serverIds -join ', ')）"
} else {
    Write-Info '服务端当前没有运行。'
}
foreach ($port in @($Port, $WorldPort, $FilePort)) {
    $owner = Get-PortOwner $port
    if (-not $owner) {
        Write-Ok "端口 $port 空闲"
    } elseif ($serverIds -contains $owner.ProcessId) {
        Write-Ok "端口 $port 由当前服务端使用"
    } else {
        Write-Err "端口 $port 被 $($owner.Name)（PID $($owner.ProcessId)）占用"
        $issues += "端口 $port 被占用"
    }
}
foreach ($port in @($script:LauncherFtpPort, $script:LauncherHttpPort)) {
    $owner = Get-PortOwner $port
    if ($owner -and ($serverIds -notcontains $owner.ProcessId)) {
        Write-Warn "客户端更新端口 $port 被 $($owner.Name)（PID $($owner.ProcessId)）占用；可能影响自动更新。"
        $warnings += "更新端口 $port 被占用"
    }
}

Write-Step '8. 日志和缓存'
$logPath = Join-Path $script:ServerRoot 'logs\hestia.log'
if (Test-Path -LiteralPath $logPath -PathType Leaf) {
    $logSize = [math]::Round((Get-Item -LiteralPath $logPath).Length / 1MB, 1)
    Write-Info "hestia.log：$logSize MB"
    if ($logSize -gt 100) {
        Write-Warn '日志文件较大，可以删除旧的 hestia.log，不影响存档。'
    }
} else {
    Write-Info '还没有服务端日志，第一次启动后才会生成。'
}
if (Test-Path -LiteralPath (Join-Path $script:ServerRoot 'extracted_paks') -PathType Container) {
    Write-Info '已有客户端表格缓存 extracted_paks。'
}

Write-Host ''
Write-Host '==============================================' -ForegroundColor Cyan
if ($issues.Count -eq 0) {
    Write-Host '自检通过：可以双击“启动服务端.bat”。' -ForegroundColor Green
    if ($warnings.Count -gt 0) {
        Write-Host "有 $($warnings.Count) 条提醒，但通常不影响启动：" -ForegroundColor Yellow
        foreach ($item in $warnings) { Write-Host "  - $item" -ForegroundColor Yellow }
    }
    exit 0
} else {
    Write-Host "自检未通过：发现 $($issues.Count) 个必须解决的问题。" -ForegroundColor Red
    foreach ($item in $issues) { Write-Host "  - $item" -ForegroundColor Red }
    Write-Host ''
    Write-Host '请按上面的提示处理，然后再运行一次“环境自检.bat”。' -ForegroundColor Yellow
    exit 1
}

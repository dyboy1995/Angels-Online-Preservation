param(
    [int]$Port = 16768,
    [int]$WorldPort = 16769,
    [int]$FilePort = 21238,
    [switch]$ServerOnly,
    [switch]$LaunchClient,
    [switch]$NoPause
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'server-common.ps1')
Set-Location -LiteralPath $script:ServerRoot

Write-Banner

function Open-GameClient {
    param([string]$ClientPath)
    if (-not $ClientPath) {
        Write-Warn '没有客户端，无法自动打开游戏。'
        return
    }
    $clientLauncher = Join-Path $ClientPath '启动客户端.bat'
    try {
        if (Test-Path -LiteralPath $clientLauncher -PathType Leaf) {
            Start-Process -FilePath $clientLauncher -WorkingDirectory $ClientPath
        } else {
            Start-Process -FilePath (Join-Path $ClientPath 'angel.dat') -WorkingDirectory $ClientPath
        }
        Write-Ok '已打开游戏客户端'
    } catch {
        Write-Warn "自动打开客户端失败：$($_.Exception.Message)"
    }
}

try {
    Write-Step '1/6 检查 Python 环境'
    $python = Find-PythonRuntime
    if (-not $python.Ok) {
        Write-Err $python.Reason
        Show-PythonHelp
        exit 1
    }
    Write-Ok "Python $($python.Version)（64 位）"
    Write-Info "位置：$($python.Exe)"

    Write-Step '2/6 检查服务端文件'
    $missing = @(Get-MissingServerFiles)
    if ($missing.Count -gt 0) {
        Write-Err '服务端文件不完整，缺少：'
        foreach ($item in $missing) { Write-Info "- $item" }
        Write-Host ''
        Write-Host '请重新复制完整的服务端文件夹，不要只复制其中一个子目录。' -ForegroundColor Yellow
        exit 1
    }
    Write-Ok '核心文件齐全'

    Write-Step '3/6 查找游戏客户端'
    $client = Find-ClientDirectory
    if ($client) {
        Write-Ok "找到客户端：$client"
        $env:AO_CLIENTE = $client
    } else {
        Write-Warn '没有找到客户端。服务端仍可启动，但客户端自动补丁和部分表格不会启用。'
        Write-Info '把客户端文件夹改名为 Client，放在服务端旁边即可。'
        Remove-Item Env:AO_CLIENTE -ErrorAction SilentlyContinue
    }

    Write-Step '4/6 检查端口'
    $existing = @(Get-ServerProcesses)
    $existingIds = @($existing | ForEach-Object { [int]$_.ProcessId })
    if ($existing.Count -gt 0) {
        Write-Ok "服务端已经在运行（PID $($existingIds -join ', ')）"
        Write-Host ''
        Write-Host "登录地址：127.0.0.1:$Port" -ForegroundColor Green
        if ($client) {
            Write-Host "可以打开：$client" -ForegroundColor Green
        }
        Write-Host '不要重复启动第二份服务端。' -ForegroundColor Yellow
        if ($LaunchClient) {
            Open-GameClient $client
        }
        exit 0
    }

    $conflicts = @()
    foreach ($checkPort in @($Port, $WorldPort, $FilePort)) {
        $owner = Get-PortOwner $checkPort
        if ($owner -and ($existingIds -notcontains $owner.ProcessId)) {
            $conflicts += $owner
        }
    }
    if ($conflicts.Count -gt 0) {
        Write-Err '下面这些端口已经被别的程序占用：'
        foreach ($item in $conflicts) {
            Write-Info "端口 $($item.Port)：$($item.Name)（PID $($item.ProcessId)）"
        }
        Write-Host ''
        Write-Host '请先关闭另一个服务端或占用端口的程序，然后再试。' -ForegroundColor Yellow
        Write-Host '查看占用：netstat -ano | findstr :16768' -ForegroundColor Gray
        exit 1
    }

    if (-not $ServerOnly) {
        foreach ($checkPort in @($script:LauncherFtpPort, $script:LauncherHttpPort)) {
            $owner = Get-PortOwner $checkPort
            if ($owner) {
                Write-Warn "更新端口 $checkPort 已被 $($owner.Name)（PID $($owner.ProcessId)）占用。"
            }
        }
    }
    Write-Ok "游戏端口 $Port / $WorldPort / $FilePort 可用"

    Write-Step '5/6 检查存档和磁盘'
    $dataDirectory = Join-Path $script:ServerRoot 'data'
    $logDirectory = Join-Path $script:ServerRoot 'logs'
    if (-not (Test-WriteAccess $dataDirectory)) {
        Write-Err 'data 文件夹不能写入。请检查文件夹权限，或换一个不是只读的位置。'
        exit 1
    }
    if (-not (Test-WriteAccess $logDirectory)) {
        Write-Err 'logs 文件夹不能写入。请检查文件夹权限。'
        exit 1
    }
    $freeGB = Get-FreeSpaceGB
    if ($freeGB -lt 1) {
        Write-Err "磁盘剩余空间只有 $freeGB GB，至少需要 1 GB。"
        exit 1
    } elseif ($freeGB -lt 2) {
        Write-Warn "磁盘剩余空间 $freeGB GB，空间偏少，建议先清出 2 GB。"
    } else {
        Write-Ok "磁盘剩余空间 $freeGB GB"
    }
    $dbCounts = Get-DatabaseCounts $python.Exe (Join-Path $dataDirectory 'cuentas.db')
    if ($dbCounts) {
        Write-Ok "存档数据库正常（账号 $($dbCounts.Accounts) 个，角色 $($dbCounts.Characters) 个）"
    } else {
        Write-Warn '没能读取 data\cuentas.db。第一次启动时会尝试重新建立。'
    }

    Write-Step '6/6 启动服务端'
    if (-not (Test-Path -LiteralPath $logDirectory -PathType Container)) {
        [System.IO.Directory]::CreateDirectory($logDirectory) | Out-Null
    }
    $stdoutPath = Join-Path $logDirectory 'server.stdout.log'
    $stderrPath = Join-Path $logDirectory 'server.stderr.log'
    $pidPath = Join-Path $logDirectory 'server.pid'
    Remove-Item Env:AO_DATOS -ErrorAction SilentlyContinue
    $env:PYTHONIOENCODING = 'utf-8'
    $env:PYTHONUTF8 = '1'
    $env:AO_CLIENT_PROTOCOL = 'cn-8.6.5.7'
    $env:AO_LOCALE = 'zh_CN'
    if ($ServerOnly) {
        $env:AO_SOLO_SERVIDOR = '1'
    } else {
        Remove-Item Env:AO_SOLO_SERVIDOR -ErrorAction SilentlyContinue
    }

    $arguments = @(
        '-u',
        ('"' + $script:ServerScript + '"'),
        '--host', $script:GameHost,
        '--port', [string]$Port,
        '--wport', [string]$WorldPort,
        '--fport', [string]$FilePort
    )
    $process = Start-Process -FilePath $python.Exe -ArgumentList $arguments -WorkingDirectory $script:ServerRoot -WindowStyle Hidden -RedirectStandardOutput $stdoutPath -RedirectStandardError $stderrPath -PassThru
    [System.IO.File]::WriteAllText($pidPath, [string]$process.Id)
    Write-Info "进程 PID：$($process.Id)"
    Write-Info '第一次启动会加载地图、物品和任务数据，可能需要 10～60 秒。'

    $deadline = (Get-Date).AddSeconds(180)
    $lastProgress = Get-Date
    $ready = $false
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 2
        $process.Refresh()
        if ($process.HasExited) {
            Show-StartupFailure "服务端启动失败，进程已退出（代码 $($process.ExitCode)）。"
            exit 1
        }
        $listening = @(Get-NetTCPConnection -State Listen -LocalPort @($Port, $WorldPort, $FilePort) -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty LocalPort -Unique)
        if ($listening.Count -eq 3) {
            $ready = $true
            break
        }
        if (((Get-Date) - $lastProgress).TotalSeconds -ge 10) {
            $elapsed = [int]((Get-Date) - $lastProgress).TotalSeconds
            Write-Host "  正在加载，请稍等……" -ForegroundColor DarkGray
            $lastProgress = Get-Date
        }
    }

    if (-not $ready) {
        Show-StartupFailure '等待 180 秒后服务端仍未就绪。'
        exit 1
    }

    Write-Ok '服务端已启动，可以进入游戏了'
    Write-Host ''
    Write-Host "登录地址：127.0.0.1:$Port" -ForegroundColor Green
    Write-Host "游戏世界：127.0.0.1:$WorldPort" -ForegroundColor Green
    Write-Host "文件服务：127.0.0.1:$FilePort" -ForegroundColor Green
    Write-Host ''
    if ($client) {
        Write-Host "客户端位置：$client" -ForegroundColor Green
        $clientLauncher = Join-Path $client '启动客户端.bat'
        if (Test-Path -LiteralPath $clientLauncher -PathType Leaf) {
            Write-Host "进入游戏：双击 $clientLauncher" -ForegroundColor Green
        } else {
            Write-Host "进入游戏：运行客户端目录中的 angel.dat" -ForegroundColor Green
        }
    } else {
        Write-Warn '没有找到客户端，请把客户端放到服务端目录下的 Client 文件夹。'
    }
    Write-Host ''
    Write-Host '这个窗口可以关闭，不会停止服务端。' -ForegroundColor Yellow
    Write-Host '停止服务端请双击“关闭服务端.bat”。' -ForegroundColor Yellow
    Write-Host '停止前请先在游戏里退到角色选择界面，避免进度没保存。' -ForegroundColor Yellow
    Write-Host ''
    Write-Host "日志目录：$logDirectory" -ForegroundColor Gray
    Write-Host "存档文件：$(Join-Path $dataDirectory 'cuentas.db')" -ForegroundColor Gray
    Write-Host "自动备份：$(Join-Path $dataDirectory 'backups')" -ForegroundColor Gray

    if ($LaunchClient) {
        Open-GameClient $client
    }
    exit 0
} catch {
    Show-StartupFailure $_.Exception.Message
    exit 1
}

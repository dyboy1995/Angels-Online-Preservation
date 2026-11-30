param([switch]$NoPause)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'server-common.ps1')
Set-Location -LiteralPath $script:ServerRoot

Write-Banner

try {
    $servers = @(Get-ServerProcesses)
    if ($servers.Count -eq 0) {
        Write-Ok '服务端没有在运行，不需要关闭。'
        $pidPath = Join-Path $script:ServerRoot 'logs\server.pid'
        if (Test-Path -LiteralPath $pidPath -PathType Leaf) {
            [System.IO.File]::Delete($pidPath)
        }
        exit 0
    }

    $ids = @($servers | ForEach-Object { [int]$_.ProcessId })
    Write-Warn "即将停止服务端（PID $($ids -join ', ')）。"
    Write-Host ''
    Write-Host '如果游戏还开着，请先退回角色选择界面，等角色进度保存。' -ForegroundColor Yellow
    Write-Host '3 秒后停止服务端……' -ForegroundColor Yellow
    Start-Sleep -Seconds 3

    foreach ($server in $servers) {
        $current = Get-CimInstance Win32_Process -Filter "ProcessId = $($server.ProcessId)" -ErrorAction SilentlyContinue
        if (-not $current -or -not $current.CommandLine) { continue }
        $pattern = [regex]::Escape($script:ServerScript)
        if ($current.CommandLine -notmatch $pattern) { continue }
        Stop-Process -Id $current.ProcessId -Force -ErrorAction SilentlyContinue
    }

    $deadline = (Get-Date).AddSeconds(15)
    do {
        $remaining = @(Get-ServerProcesses)
        if ($remaining.Count -eq 0) { break }
        Start-Sleep -Milliseconds 500
    } while ((Get-Date) -lt $deadline)

    $remaining = @(Get-ServerProcesses)
    if ($remaining.Count -gt 0) {
        Write-Err "服务端还没有完全停止（PID $($remaining.ProcessId -join ', ')）。"
        Write-Info '可以稍等几秒再运行一次“关闭服务端.bat”。'
        exit 1
    }

    $pidPath = Join-Path $script:ServerRoot 'logs\server.pid'
    if (Test-Path -LiteralPath $pidPath -PathType Leaf) {
        [System.IO.File]::Delete($pidPath)
    }
    Write-Ok '服务端已停止'
    Write-Info '这个脚本不会删除账号、角色、物品或备份。'
    exit 0
} catch {
    Write-Err $_.Exception.Message
    exit 1
}

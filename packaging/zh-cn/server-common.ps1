$script:ServerRoot = $PSScriptRoot
$script:ServerScript = Join-Path $script:ServerRoot 'server\app.py'
$script:GameHost = '127.0.0.1'
$script:LauncherFtpPort = 2121
$script:LauncherHttpPort = 8280

function Write-Banner {
    Write-Host ''
    Write-Host '==============================================' -ForegroundColor Cyan
    Write-Host '      天使之恋 Online - 本地服务端' -ForegroundColor Cyan
    Write-Host '==============================================' -ForegroundColor Cyan
    Write-Host ''
}

function Write-Step {
    param([string]$Text)
    Write-Host ''
    Write-Host ">>> $Text" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Text)
    Write-Host "  [OK] $Text" -ForegroundColor Green
}

function Write-Warn {
    param([string]$Text)
    Write-Host "  [注意] $Text" -ForegroundColor Yellow
}

function Write-Err {
    param([string]$Text)
    Write-Host "  [错误] $Text" -ForegroundColor Red
}

function Write-Info {
    param([string]$Text)
    Write-Host "  $Text" -ForegroundColor Gray
}

function Find-PythonRuntime {
    $candidates = New-Object System.Collections.ArrayList
    $seen = @{}

    $addCandidate = {
        param([string]$Exe, [string[]]$Arguments)
        if (-not $Exe) { return }
        $full = [System.IO.Path]::GetFullPath($Exe)
        if ($seen.ContainsKey($full.ToLowerInvariant())) { return }
        $seen[$full.ToLowerInvariant()] = $true
        $argumentList = @()
        if ($Arguments) { $argumentList = @($Arguments) }
        [void]$candidates.Add([pscustomobject]@{ Exe = $full; Arguments = $argumentList })
    }

    if ($env:AO_PYTHON) {
        & $addCandidate $env:AO_PYTHON @()
    }

    $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($pyLauncher -and $pyLauncher.Source) {
        & $addCandidate $pyLauncher.Source @('-3')
    }

    $python = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($python -and $python.Source -and $python.Source -notlike '*WindowsApps*') {
        & $addCandidate $python.Source @()
    }

    $python3 = Get-Command python3.exe -ErrorAction SilentlyContinue
    if ($python3 -and $python3.Source -and $python3.Source -notlike '*WindowsApps*') {
        & $addCandidate $python3.Source @()
    }

    $patterns = New-Object System.Collections.ArrayList
    if ($env:LOCALAPPDATA) {
        [void]$patterns.Add((Join-Path $env:LOCALAPPDATA 'Programs\Python\Python3*\python.exe'))
    }
    [void]$patterns.Add('C:\Python3*\python.exe')
    if ($env:ProgramFiles) {
        [void]$patterns.Add((Join-Path $env:ProgramFiles 'Python3*\python.exe'))
    }
    foreach ($pattern in $patterns) {
        foreach ($found in @(Get-ChildItem -Path $pattern -ErrorAction SilentlyContinue)) {
            if ($found.FullName -like '*WindowsApps*') { continue }
            & $addCandidate $found.FullName @()
        }
    }

    $probeCode = "import sys,struct; print(sys.executable); print('%d.%d.%d' % sys.version_info[:3]); print(8*struct.calcsize('P'))"
    $sawOldPython = $false
    $saw32Bit = $false

    foreach ($candidate in $candidates) {
        try {
            $probeArgs = @()
            if ($candidate.Arguments) { $probeArgs = @($candidate.Arguments) }
            $probeArgs += @('-c', $probeCode)
            $probe = @(& $candidate.Exe @probeArgs 2>$null)
            if ($LASTEXITCODE -ne 0 -or $probe.Count -lt 3) { continue }
            $lines = @($probe | ForEach-Object { ([string]$_).Trim() })
            $exe = $lines[0]
            $versionText = $lines[1]
            $bits = 0
            [void][int]::TryParse($lines[2], [ref]$bits)
            if (-not $exe -or -not $versionText) { continue }

            $version = $null
            try { $version = [version]$versionText } catch { continue }
            if ($version -lt [version]'3.10') {
                $sawOldPython = $true
                continue
            }
            if ($bits -ne 64) {
                $saw32Bit = $true
                continue
            }
            return [pscustomobject]@{
                Ok = $true
                Exe = $exe
                Version = $versionText
                Bits = $bits
                Reason = ''
            }
        } catch {
            continue
        }
    }

    $reason = '没有找到可用的 Python 3.10 或更高版本。'
    if ($sawOldPython) {
        $reason = '找到了 Python，但版本低于 3.10。'
    } elseif ($saw32Bit) {
        $reason = '找到了 Python，但不是 64 位版本。'
    }
    return [pscustomobject]@{
        Ok = $false
        Exe = ''
        Version = ''
        Bits = 0
        Reason = $reason
    }
}

function Show-PythonHelp {
    Write-Host ''
    Write-Host '请先安装 Python 3.12 64 位（3.10 以上也可以）：' -ForegroundColor Yellow
    Write-Host '  https://www.python.org/downloads/windows/' -ForegroundColor Cyan
    Write-Host ''
    Write-Host '安装时一定要勾选：' -ForegroundColor Yellow
    Write-Host '  Add python.exe to PATH' -ForegroundColor White
    Write-Host ''
    Write-Host '装完后关闭这个窗口，重新双击“环境自检.bat”。' -ForegroundColor Yellow
    Write-Host '不需要安装 MySQL、Java、Node.js，也不需要 pip 安装任何东西。' -ForegroundColor Gray
}

function Test-IsClientDirectory {
    param([string]$Path)
    if (-not $Path -or -not (Test-Path -LiteralPath $Path -PathType Container)) {
        return $false
    }
    $hasExe = (Test-Path -LiteralPath (Join-Path $Path 'angel.dat') -PathType Leaf) -or
              (Test-Path -LiteralPath (Join-Path $Path 'Angel.exe') -PathType Leaf)
    if (-not $hasExe) { return $false }
    $pak = Get-ChildItem -LiteralPath $Path -Filter '*.pak' -File -ErrorAction SilentlyContinue |
        Select-Object -First 1
    return [bool]$pak
}

function Find-ClientDirectory {
    $candidates = New-Object System.Collections.ArrayList
    foreach ($name in @('Client', 'client', '客户端', '游戏客户端', 'Angels Online')) {
        [void]$candidates.Add((Join-Path $script:ServerRoot $name))
    }
    [void]$candidates.Add($script:ServerRoot)

    $parent = Split-Path -Parent $script:ServerRoot
    if ($parent) {
        foreach ($name in @('天使之恋Online', 'Angels Online', 'Client', 'client')) {
            [void]$candidates.Add((Join-Path $parent $name))
        }
    }
    [void]$candidates.Add('D:\天使之恋Online')
    [void]$candidates.Add('D:\client')

    $seen = @{}
    foreach ($candidate in $candidates) {
        try {
            $full = [System.IO.Path]::GetFullPath($candidate)
            if ($seen.ContainsKey($full.ToLowerInvariant())) { continue }
            $seen[$full.ToLowerInvariant()] = $true
            if (Test-IsClientDirectory $full) {
                return $full
            }
        } catch {
            continue
        }
    }
    return ''
}

function Get-ServerProcesses {
    $pattern = [regex]::Escape($script:ServerScript)
    @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -and $_.CommandLine -match $pattern })
}

function Get-PortOwner {
    param([int]$Port)
    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if (-not $listener) { return $null }
    $process = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
    $name = '未知程序'
    if ($process) { $name = $process.ProcessName }
    return [pscustomobject]@{
        Port = $Port
        ProcessId = [int]$listener.OwningProcess
        Name = $name
    }
}

function Get-MissingServerFiles {
    $required = @(
        'server\app.py',
        'server\cuentas.py',
        'server\login.py',
        'server\plantillas\portales.json',
        'server\plantillas\client_tables.json',
        'proto\codec.py',
        'proto\messages.py',
        'proto\framing.py',
        'proto\handshake.py',
        'corpus\content.db',
        'data\localization\zh_CN.json',
        'data\cuentas.db',
        'data\noticias.json',
        'data\gm.txt'
    )
    $missing = @()
    foreach ($relative in $required) {
        $path = Join-Path $script:ServerRoot $relative
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            $missing += $relative
        }
    }
    return $missing
}

function Test-WriteAccess {
    param([string]$Directory)
    try {
        if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
            [System.IO.Directory]::CreateDirectory($Directory) | Out-Null
        }
        $probe = Join-Path $Directory ('.write-test-' + [guid]::NewGuid().ToString('N'))
        [System.IO.File]::WriteAllText($probe, 'ok')
        [System.IO.File]::Delete($probe)
        return $true
    } catch {
        return $false
    }
}

function Get-FreeSpaceGB {
    try {
        $rootPath = [System.IO.Path]::GetPathRoot($script:ServerRoot)
        $drive = New-Object System.IO.DriveInfo($rootPath)
        return [math]::Round($drive.AvailableFreeSpace / 1GB, 1)
    } catch {
        return 0
    }
}

function Get-DatabaseCounts {
    param([string]$PythonExe, [string]$DatabasePath)
    if (-not $PythonExe -or -not (Test-Path -LiteralPath $DatabasePath -PathType Leaf)) {
        return $null
    }
    $code = "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print(c.execute('select count(*) from cuentas').fetchone()[0]); print(c.execute('select count(*) from personajes').fetchone()[0]); c.close()"
    try {
        $out = @(& $PythonExe -c $code $DatabasePath 2>$null)
        if ($LASTEXITCODE -ne 0 -or $out.Count -lt 2) { return $null }
        return [pscustomobject]@{
            Accounts = [int]$out[0]
            Characters = [int]$out[1]
        }
    } catch {
        return $null
    }
}

function Show-LogTail {
    param([string]$Name, [int]$Lines = 20)
    $path = Join-Path $script:ServerRoot "logs\$Name"
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        Write-Host ''
        Write-Host "----- $Name（最后 $Lines 行）-----" -ForegroundColor DarkGray
        Get-Content -LiteralPath $path -Tail $Lines -Encoding UTF8 -ErrorAction SilentlyContinue |
            ForEach-Object { Write-Host $_ -ForegroundColor DarkGray }
        Write-Host '----------------------------------------' -ForegroundColor DarkGray
    }
}

function Show-StartupFailure {
    param([string]$Reason)
    Write-Err $Reason
    Show-LogTail 'server.stderr.log' 30
    Show-LogTail 'hestia.log' 30
    Write-Host ''
    Write-Host '可以把 logs 文件夹发给帮你搭建的人。' -ForegroundColor Yellow
}

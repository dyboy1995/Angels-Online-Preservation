@echo off
rem ASCII only, CRLF line endings. Keep this file free of Chinese text:
rem cmd.exe misparses UTF-8 / LF-only .bat files on some Windows builds.
setlocal
set "AO_GAME_DIR=%~dp0"
if not exist "%AO_GAME_DIR%angel.dat" (
    echo angel.dat was not found. Keep this script in the game folder.
    pause
    exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference = 'Stop'; try { $startInfo = New-Object System.Diagnostics.ProcessStartInfo; $startInfo.FileName = Join-Path $env:AO_GAME_DIR 'angel.dat'; $startInfo.WorkingDirectory = $env:AO_GAME_DIR; $startInfo.UseShellExecute = $false; $process = [System.Diagnostics.Process]::Start($startInfo); Write-Host ('Client started (PID ' + $process.Id + '). START.EXE was not used.') } catch { Write-Host $_.Exception.Message; exit 1 }"
set "result=%errorlevel%"
if not "%result%"=="0" pause
exit /b %result%

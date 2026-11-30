@echo off
rem ASCII only. Do not add Chinese text to this file: cmd.exe misparses
rem UTF-8 .bat files on some Windows builds (it changes code page with
rem "chcp 65001" and then drops bytes from the following lines). All the
rem Chinese messages live in the .ps1 files, which PowerShell reads as
rem UTF-8 with BOM.
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-server.ps1" -LaunchClient
set "RC=%ERRORLEVEL%"
echo.
pause
exit /b %RC%

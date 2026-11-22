@echo off
setlocal
echo Return to character selection or exit the game before restarting the server.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0restart-local.ps1"
set "result=%errorlevel%"
if not "%result%"=="0" echo Restart failed. Check the message above.
pause
exit /b %result%

@echo off
setlocal
chcp 65001 >nul
"%~dp0.venv\Scripts\python.exe" -I "%~dp0tools\limpiar_items_angel.py" %*
set "result=%errorlevel%"
if not "%result%"=="0" echo.
pause
exit /b %result%

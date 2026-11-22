@echo off
setlocal
"%~dp0.venv\Scripts\python.exe" "%~dp0tools\capturar_mall_cn.py"
set "result=%errorlevel%"
if not "%result%"=="0" echo Capture session ended (code %result%). See the messages above.
pause
exit /b %result%

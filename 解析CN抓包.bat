@echo off
setlocal
"%~dp0.venv\Scripts\python.exe" "%~dp0tools\extraer_dialogos_cn.py"
if errorlevel 1 goto fin
"%~dp0.venv\Scripts\python.exe" "%~dp0tools\compilar_dialogos_cn.py"
:fin
pause
exit /b 0

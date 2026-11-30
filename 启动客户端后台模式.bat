@echo off
setlocal
set "ROOT=%~dp0"
set "PY=%ROOT%.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo Python runtime not found: %PY%
    pause
    exit /b 1
)
"%PY%" "%ROOT%tools\abrir_cliente_fondo.py" %*
if errorlevel 1 pause
exit /b %errorlevel%

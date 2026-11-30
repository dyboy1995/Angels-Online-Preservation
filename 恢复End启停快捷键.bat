@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
echo 请先自行退出游戏客户端。本工具不会关闭或启动游戏。
"%~dp0.venv\Scripts\python.exe" "%~dp0tools\autocombat_end.py" restore
set "AUTOCOMBAT_EXIT=%ERRORLEVEL%"
if not "%AUTOCOMBAT_EXIT%"=="0" (
    echo 恢复未完成，请查看上面的原因。
) else (
    echo 已恢复安装前的客户端和自动战斗脚本。
)
pause
exit /b %AUTOCOMBAT_EXIT%

@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
echo 请先自行退出游戏。本工具恢复到上一版 End 桥接，不会关闭或启动游戏。
"%~dp0.venv\Scripts\python.exe" "%~dp0tools\autocombat_end.py" rollback
set "AUTOCOMBAT_EXIT=%ERRORLEVEL%"
if not "%AUTOCOMBAT_EXIT%"=="0" (
    echo 恢复未完成，请查看上面的原因。
) else (
    echo 已恢复上一版，下次启动游戏生效。
)
pause
exit /b %AUTOCOMBAT_EXIT%

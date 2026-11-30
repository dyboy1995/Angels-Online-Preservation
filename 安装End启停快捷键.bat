@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
echo 请先自行退出游戏客户端。本工具不会关闭或启动游戏。
"%~dp0.venv\Scripts\python.exe" "%~dp0tools\autocombat_end.py" install
set "AUTOCOMBAT_EXIT=%ERRORLEVEL%"
if not "%AUTOCOMBAT_EXIT%"=="0" (
    echo 安装未完成，请查看上面的原因。
) else (
    echo 下次启动游戏后默认暂停，按 End 开启，再按 End 暂停。
)
pause
exit /b %AUTOCOMBAT_EXIT%

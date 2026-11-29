@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\Install-CodexLulu.ps1" %*
set "LULU_EXIT_CODE=%errorlevel%"
echo.
pause
exit /b %LULU_EXIT_CODE%

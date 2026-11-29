@echo off
setlocal
pushd "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" src\main.py %*
    goto finished
)
where py >nul 2>nul
if not errorlevel 1 (
    py -3 src\main.py %*
) else (
    python src\main.py %*
)
:finished
set "LULU_EXIT_CODE=%errorlevel%"
if not "%LULU_EXIT_CODE%"=="0" (
    echo.
    echo Lulu could not start. Python 3.11 or later with Tkinter is required.
    echo No packages are installed by this launcher.
    pause
)
popd
exit /b %LULU_EXIT_CODE%

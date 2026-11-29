@echo off
setlocal
pushd "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install --index-url https://pypi.org/simple --only-binary=:all: -r requirements.txt
if errorlevel 1 goto failed
echo Lulu local pet is ready. Run Start-Lulu.cmd.
popd
exit /b 0
:failed
echo Setup failed. Your global Python was not changed.
popd
pause
exit /b 1

@echo off
setlocal
cd /d "%~dp0"

if exist "%~dp0.venv\Scripts\python.exe" goto run_venv

where py >nul 2>nul
if not errorlevel 1 goto run_py

where python >nul 2>nul
if not errorlevel 1 goto run_python

echo Python 3.10 or later was not found. Install Python and try again.
pause
exit /b 1

:run_venv
"%~dp0.venv\Scripts\python.exe" "%~dp0app.py"
goto check_result

:run_py
py -3 "%~dp0app.py"
goto check_result

:run_python
python "%~dp0app.py"

:check_result
if errorlevel 1 (
    echo FinSentix exited with an error.
    pause
    exit /b 1
)
exit /b 0

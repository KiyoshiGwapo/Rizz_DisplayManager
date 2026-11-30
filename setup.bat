@echo off
rem Creates a virtual environment and installs dependencies.
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
if not exist .venv (
    echo Creating virtual environment...
    %PY% -m venv .venv || goto :fail
)
.venv\Scripts\python -m pip install --upgrade pip || goto :fail
.venv\Scripts\python -m pip install -r requirements.txt || goto :fail
echo.
echo Setup complete. Start the app with run.bat
exit /b 0
:fail
echo Setup failed. Make sure Python 3.10+ is installed and on PATH.
exit /b 1

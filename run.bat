@echo off
rem Single command to launch the app (runs setup automatically the first time).
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call setup.bat || exit /b 1
.venv\Scripts\python main.py %*

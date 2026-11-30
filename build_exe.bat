@echo off
rem Builds a standalone dist\DisplayManager\DisplayManager.exe with PyInstaller.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call setup.bat || exit /b 1
.venv\Scripts\python -m pip install pyinstaller || exit /b 1
.venv\Scripts\pyinstaller --noconfirm --windowed --name DisplayManager ^
    --add-data "displaymanager\assets;displaymanager\assets" main.py

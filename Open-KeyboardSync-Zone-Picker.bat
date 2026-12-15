@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo KeyboardSync Python environment is missing. See README.md for setup.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m keyboardsync.zone_picker
if errorlevel 1 pause

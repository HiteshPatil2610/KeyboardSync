@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" -m keyboardsync.gui
) else (
    start "" ".venv\Scripts\python.exe" -m keyboardsync.gui
)

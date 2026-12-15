@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo KeyboardSync Python environment was not found.
    echo Open a Command Prompt in this folder and install the project first.
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m keyboardsync.preview

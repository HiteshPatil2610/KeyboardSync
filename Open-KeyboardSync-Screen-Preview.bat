@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo KeyboardSync Python environment was not found.
    echo Open a Command Prompt in this folder and install the project first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m keyboardsync.preview
set "exit_code=%ERRORLEVEL%"
if not "%exit_code%"=="0" echo The screen color preview exited with code %exit_code%.
echo.
pause
exit /b %exit_code%

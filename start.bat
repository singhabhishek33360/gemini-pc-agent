@echo off
title Gemini PC Agent - Connect & Run
cd /d "%~dp0"

where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please install Python 3.11+ from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

python main.py %*
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [INFO] Program exited with code %ERRORLEVEL%.
    pause
)

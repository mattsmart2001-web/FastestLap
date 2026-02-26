@echo off
title FastestLap — Racing IQ Overlay

echo.
echo  ==========================================
echo   FastestLap  ^|  Racing IQ Overlay
echo  ==========================================
echo.
echo  Setup checklist:
echo   [1] This window — keep it open while streaming
echo   [2] StreamerBot — import the actions from the streamerbot\ folder
echo   [3] OBS — add Browser Source: http://localhost:3000/overlay.html
echo   [4] Admin panel (optional): http://localhost:3000/admin.html
echo.

:: Check Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found.
    echo         Download it from https://www.python.org/downloads/
    echo         Tick "Add Python to PATH" during install, then re-run this file.
    pause
    exit /b 1
)

:: Install / upgrade dependencies silently
echo [*] Checking dependencies...
pip install -r requirements.txt -q --disable-pip-version-check
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies. Check your internet connection.
    pause
    exit /b 1
)

echo [*] Starting server...
echo.

python server.py

echo.
echo [!] Server stopped.
pause

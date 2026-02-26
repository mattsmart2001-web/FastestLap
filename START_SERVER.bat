@echo off
title FastestLap — Racing IQ Overlay

echo.
echo  ==========================================
echo   FastestLap  ^|  Racing IQ Overlay
echo  ==========================================
echo.
echo  [1] Keep this window open while streaming
echo  [2] OBS Browser Source: http://localhost:3000/public/overlay.html
echo  [3] StreamerBot: import actions from the streamerbot\ folder
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found.
    echo         Download: https://www.python.org/downloads/
    echo         Tick "Add Python to PATH" during install, then re-run.
    pause
    exit /b 1
)

python start_server.py
pause

@echo off
title FastestLap — Racing IQ Overlay

echo.
echo  =========================================
echo   FastestLap  ^|  Racing IQ Overlay
echo  =========================================
echo.
echo  How to use:
echo   1. This window must stay open while streaming
echo   2. In OBS: add Browser Source ^> http://localhost:3000/overlay.html
echo   3. Admin panel: http://localhost:3000/admin.html
echo.
echo  YouTube chat (optional):
echo   Edit config.json with your API key + video ID to let viewers
echo   type  !lap 1:42.500  directly in YouTube chat.
echo   Without it, use the admin panel to control everything manually.
echo.

:: Check Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found.
    echo         Download it from https://www.python.org/downloads/
    echo         Make sure to tick "Add Python to PATH" during install.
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

:: Auto-create config.json from example if missing
if not exist config.json (
    copy config.example.json config.json >nul
    echo [*] config.json created — edit it to add YouTube API key (optional).
    echo.
)

echo [*] Starting server...
echo.

python server.py

echo.
echo [!] Server stopped.
pause

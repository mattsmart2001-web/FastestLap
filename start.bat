@echo off
title FastestLap — Lap Time Prediction

echo.
echo  ######################################
echo  #   FastestLap - Racing IQ Overlay   #
echo  ######################################
echo.

:: Check Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Install Python from https://python.org
    pause
    exit /b 1
)

:: Install / upgrade dependencies silently
echo [*] Checking dependencies...
pip install -r requirements.txt -q --disable-pip-version-check
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

:: Copy example config if no config.json yet
if not exist config.json (
    echo.
    echo [!] config.json not found.
    echo [!] A default config.json has been created - edit it to add your Twitch details.
    echo.
    copy config.example.json config.json >nul
)

echo [*] Starting server...
echo.
python server.py

pause

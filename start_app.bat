@echo off
title KisanSaathi-AI (किसान साथी) - Farm Ready Launcher
chcp 65001 >nul
cls

echo ================================================================================
echo   🌾 KisanSaathi-AI (किसान साथी) — Farm-Ready Agricultural Voice Assistant
echo ================================================================================
echo.
echo [1/3] Checking environment and Python dependencies...
set PYTHONPATH=backend;.
set PYTHONIOENCODING=utf-8

:: Check if .env exists
if not exist ".env" (
    echo [!] WARNING: .env file not found. Copying .env.example...
    copy .env.example .env >nul
)

echo [2/3] Starting FastAPI Backend on http://0.0.0.0:8000 ...
start "KisanSaathi Backend Server" /min cmd /c "set PYTHONPATH=backend;.&& set PYTHONIOENCODING=utf-8&& python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000"

:: Wait 2 seconds for backend to initialize
timeout /t 2 /nobreak >nul

echo [3/3] Starting Frontend Web Interface on http://0.0.0.0:5173 ...
start "KisanSaathi Frontend UI" /min cmd /c "cd frontend && npm.cmd run dev -- --host 0.0.0.0"

:: Wait 2 seconds for frontend to spin up
timeout /t 2 /nobreak >nul

:: Detect primary local IP
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4 Address" /c:"IP Address"') do (
    set LOCAL_IP=%%a
    goto :ip_found
)
:ip_found
set LOCAL_IP=%LOCAL_IP: =%

cls
echo ================================================================================
echo   🌾 KisanSaathi-AI (किसान साथी) IS RUNNING & READY FOR FARM USE!
echo ================================================================================
echo.
echo   💻 On This Computer:
echo      Web App URL:    http://localhost:5173 (or http://localhost:8000)
echo      API Docs:       http://localhost:8000/docs
echo.
echo   📱 On Farmer's Smartphone or Tablet (Connected to same Wi-Fi / Hotspot):
echo      Open Browser:   http://%LOCAL_IP%:5173 (or http://%LOCAL_IP%:8000)
echo.
echo   ✨ Active Features:
echo      🎙️ Live Gnani Prisma STT + Timbre TTS (Voice Queries in Hindi)
echo      🎯 AI Soil Health Card & Crop Profit Advisor (Western UP Pilot)
echo      🛡️ 100%% Banned Pesticide Interception & Emergency 108 Triage
echo      📶 Resilient Offline Fallback (Works even with patchy farm internet)
echo.
echo ================================================================================
echo   Opening browser now... (Press Ctrl+C or close this window to exit)
echo ================================================================================

start http://localhost:5173

:: Keep window open
pause >nul

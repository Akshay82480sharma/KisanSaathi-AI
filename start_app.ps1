# ==============================================================================
# KisanSaathi-AI (किसान साथी) — PowerShell Farm Launcher
# ==============================================================================

Write-Host "================================================================================" -ForegroundColor Green
Write-Host "  🌾 KisanSaathi-AI (किसान साथी) — Farm-Ready Agricultural Voice Assistant" -ForegroundColor Yellow
Write-Host "================================================================================" -ForegroundColor Green

$env:PYTHONPATH = "backend;."
$env:PYTHONIOENCODING = "utf-8"

# 1. Start Backend in separate process
Write-Host "[1/2] Starting FastAPI Backend on http://0.0.0.0:8000 ..." -ForegroundColor Cyan
$backendProcess = Start-Process python -ArgumentList "-m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000" -PassThru -WindowStyle Minimized

Start-Sleep -Seconds 2

# 2. Start Frontend in separate process
Write-Host "[2/2] Starting Frontend UI on http://0.0.0.0:5173 ..." -ForegroundColor Cyan
Set-Location "frontend"
$frontendProcess = Start-Process cmd.exe -ArgumentList "/c npm.cmd run dev -- --host 0.0.0.0" -PassThru -WindowStyle Minimized
Set-Location ".."

Start-Sleep -Seconds 2

# 3. Detect IP address
$localIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -like "192.168.*" -or $_.IPAddress -like "10.*" } | Select-Object -First 1).IPAddress
if (-not $localIp) { $localIp = "127.0.0.1" }

Clear-Host
Write-Host "================================================================================" -ForegroundColor Green
Write-Host "  🌾 KisanSaathi-AI IS LIVE AND READY FOR FARM USE!" -ForegroundColor Yellow
Write-Host "================================================================================" -ForegroundColor Green
Write-Host ""
Write-Host "  💻 On this Computer:      http://localhost:5173 (or http://localhost:8000)" -ForegroundColor White
Write-Host "  📱 On Farmer's Smartphone: http://${localIp}:5173 (or http://${localIp}:8000)" -ForegroundColor Green
Write-Host "     (Connect phone to the same Wi-Fi or mobile hotspot)" -ForegroundColor Gray
Write-Host ""
Write-Host "  ✨ Features Ready in the Field:" -ForegroundColor White
Write-Host "     🎙️ Live Gnani Prisma v2.5 STT & Timbre v2.5 TTS (Real-time Speech)" -ForegroundColor Cyan
Write-Host "     🎯 AI Soil Health & Profit Advisor (Soil Card, Fertilizer Bags, Mandi Profit)" -ForegroundColor Cyan
Write-Host "     🛡️ CIBRC Banned Chemical Safety Guardrails & 108 Emergency Dialer" -ForegroundColor Cyan
Write-Host "     📶 Resilient Offline Fallback (Auto-adapts to patchy field internet)" -ForegroundColor Cyan
Write-Host ""
Write-Host "================================================================================" -ForegroundColor Green
Write-Host "Opening http://localhost:5173 in browser..." -ForegroundColor Yellow

Start-Process "http://localhost:5173"

Write-Host "Press Enter to stop all servers and exit..." -ForegroundColor Gray
Read-Host

Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue
Write-Host "Servers stopped cleanly." -ForegroundColor Yellow

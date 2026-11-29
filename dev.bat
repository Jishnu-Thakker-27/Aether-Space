@echo off
title Aether Space — Vite + FastAPI Dev Mode
echo ========================================================
echo   Starting Aether Space Development Mode
echo   Frontend (Vite HMR): http://localhost:5173
echo   Backend (FastAPI):   http://localhost:8000
echo ========================================================
cd /d "%~dp0"

:: Auto-free port 8000 if occupied by a stale process
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    echo Freeing port 8000 from previous process PID %%a...
    taskkill /f /pid %%a >nul 2>&1
)

start "Aether FastAPI Backend" cmd /c "python server.py 8000"
start http://localhost:5173
npm run dev
pause

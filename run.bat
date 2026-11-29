@echo off
title Aether Space — AI Chatbot Server
echo ========================================================
echo   Starting Aether Space Server (FastAPI + Vite)
echo   Conflict-Free Auto Port Manager Active
echo ========================================================
cd /d "%~dp0"

:: Auto-free port 8000 if occupied by a stale zombie process
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    echo Freeing port 8000 from previous process PID %%a...
    taskkill /f /pid %%a >nul 2>&1
)

start http://127.0.0.1:8000
python server.py 8000
pause

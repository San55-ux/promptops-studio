@echo off
title PromptOps Studio Launcher
echo ===================================================
echo             PROMPTOPS STUDIO LAUNCHER              
echo ===================================================
echo.
echo [1/2] Starting backend FastAPI server in a new window...
start "PromptOps Studio Backend" cmd /k "cd backend && .venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo.
echo [2/2] Launching frontend dashboard in default browser...
:: Wait 2 seconds for server boot-up
timeout /t 2 /nobreak > nul
start "" "frontend\index.html"

echo.
echo ===================================================
echo Success! Keep the Backend console window running.
echo To stop the server, close the Backend console window.
echo ===================================================
echo.
pause

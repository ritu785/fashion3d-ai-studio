@echo off
title Fashion3D AI Studio Launcher
echo ====================================================
echo   Fashion3D AI Studio - Starting Backend & Frontend
echo ====================================================
cd /d "%~dp0"

start "Fashion3D Backend (FastAPI)" cmd /k "cd /d "%~dp0backend" && "%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
start "Fashion3D Frontend (React + Three.js)" cmd /k "cd /d "%~dp0frontend" && npm.cmd run dev"

echo.
echo Backend API Docs: http://127.0.0.1:8000/docs
echo Studio Web App:   http://localhost:5173
echo.
pause

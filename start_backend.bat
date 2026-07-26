@echo off
title KSP Backend - FastAPI Server
color 1F
echo ============================================================
echo   KSP Crime Intelligence Platform — Backend Startup
echo ============================================================
echo.

cd /d "c:\Users\USHA\OneDrive\Desktop\AI crime\backend"

REM Step 1: Install all Python dependencies
echo [1/4] Installing Python dependencies...
pip install -r requirements.txt
echo.

REM Step 2: Delete stale SQLite DB so it regenerates with fixed schema
echo [2/4] Clearing stale database for clean schema rebuild...
if exist "ksp_db.db" (
    del /f /q "ksp_db.db"
    echo       Old ksp_db.db removed.
) else (
    echo       No existing DB found - will create fresh.
)
echo.

REM Step 3: Run pre-flight import check
echo [3/4] Running pre-flight import check...
python preflight_check.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Pre-flight check failed. Fix the errors above then re-run.
    pause
    exit /b 1
)
echo.

REM Step 4: Start uvicorn
echo [4/4] Starting FastAPI backend on http://localhost:8000
echo       API Docs: http://localhost:8000/docs
echo.
uvicorn app.main:app --reload --port 8000 --host 0.0.0.0

pause

@echo off
title KSP Frontend - Vite Dev Server
color 2F
echo ============================================================
echo   KSP Crime Intelligence Platform — Frontend Server
echo ============================================================
echo.

cd /d "c:\Users\USHA\OneDrive\Desktop\AI crime\frontend"

REM Install node modules if missing
if not exist "node_modules" (
    echo [SETUP] node_modules not found. Running npm install...
    npm install
    echo.
) else (
    echo [SETUP] node_modules found. Skipping install.
    echo.
)

REM Start frontend
echo [START] Launching Vite dev server on http://localhost:5173
echo.
npm run dev

pause

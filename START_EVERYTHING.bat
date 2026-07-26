@echo off
title KSP Platform — START EVERYTHING
color 1F
echo.
echo  ================================================================
echo   KSP CRIME INTELLIGENCE PLATFORM  ^|  Hackathon Demo
echo  ================================================================
echo.

set BACKEND=c:\Users\USHA\OneDrive\Desktop\AI crime\backend
set FRONTEND=c:\Users\USHA\OneDrive\Desktop\AI crime\frontend

REM ── Step 1: Install Python packages ──────────────────────────────
echo  [1/4] Installing Python dependencies...
cd /d "%BACKEND%"
pip install -r requirements.txt --quiet
echo        Done.
echo.

REM ── Step 2: Delete old database so uvicorn auto-seeds fresh ──────
echo  [2/4] Clearing old database...
if exist "%BACKEND%\ksp_db.db" (
    del /f /q "%BACKEND%\ksp_db.db"
    echo        Old ksp_db.db deleted.
) else (
    echo        No old DB found.
)
echo.

REM ── Step 3: Install frontend packages ────────────────────────────
echo  [3/4] Checking frontend packages...
cd /d "%FRONTEND%"
if not exist "node_modules\" (
    echo        Installing npm packages...
    npm install
) else (
    echo        node_modules already installed.
)
echo.

REM ── Step 4: Start both servers ───────────────────────────────────
echo  [4/4] Starting servers...
echo.
echo        Backend  ^>  http://localhost:8000
echo        Frontend ^>  http://localhost:5173
echo.

cd /d "%BACKEND%"
start "KSP Backend :8000" cmd /k "uvicorn app.main:app --reload --port 8000 --host 0.0.0.0"

timeout /t 3 /nobreak > nul

cd /d "%FRONTEND%"
start "KSP Frontend :5173" cmd /k "npm run dev"

timeout /t 3 /nobreak > nul

echo.
echo  ================================================================
echo   WAIT ~15 seconds for backend to finish seeding, then open:
echo.
echo     http://localhost:5173
echo.
echo   DEMO LOGIN (no terminal needed):
echo     1. Click any role button  [SCRB Admin / District Officer / ...]
echo     2. Click  [Initiate Verification]
echo     3. Click  [Email]
echo     4. Click  [Auto-fill Demo OTP]
echo     5. Click  [Authorize Access]
echo.
echo   Dashboard data: 300 FIRs, 15 officers, 80 suspects, 300 victims
echo  ================================================================
echo.
echo  Press any key to close this window (servers keep running).
pause > nul

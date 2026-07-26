@echo off
title KSP — Reset DB + Restart Backend
color 1F
echo.
echo  ============================================================
echo   RESETTING DATABASE with station_officer (replaces auditor)
echo  ============================================================
echo.

set BACKEND=c:\Users\USHA\OneDrive\Desktop\AI crime\backend

REM ── Kill any running uvicorn on port 8000
echo  [1/3] Stopping existing backend...
for /f "tokens=5" %%a in ('netstat -aon ^| find ":8000" ^| find "LISTENING"') do (
    taskkill /PID %%a /F >nul 2>&1
)
echo        Done.
echo.

REM ── Delete ALL .db files in backend folder
echo  [2/3] Deleting old database...
cd /d "%BACKEND%"
del /f /q /s "*.db" 2>nul
echo        ksp_db.db deleted.
echo.

REM ── Restart backend (auto-seeds fresh with station_officer)
echo  [3/3] Starting backend — watch for seed output...
echo.
echo        WAIT for:  [DB] All tables seeded successfully!
echo        Then login with:
echo            username: station_officer
echo            password: KspPassword123!
echo.

start "KSP Backend :8000" cmd /k "cd /d "%BACKEND%" && uvicorn app.main:app --reload --port 8000 --host 0.0.0.0"

echo.
echo  Backend window opened. Close this window.
timeout /t 3 /nobreak > nul

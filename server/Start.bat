@echo off
setlocal
cd /d "%~dp0.."
set "PORT=3001"
netstat -ano -p tcp | findstr /R /C:":%PORT% .*LISTENING" >nul
if not errorlevel 1 (
    powershell -NoProfile -Command "try { $health = Invoke-RestMethod -Uri 'http://127.0.0.1:3001/api/health' -TimeoutSec 2; if ($health.status -eq 'OK') { exit 0 } } catch {}; exit 1"
    if not errorlevel 1 (
        echo UTH Chatbot backend is already running on port %PORT%.
        pause
        exit /b 0
    )
    echo Port %PORT% is already in use by another process.
    pause
    exit /b 1
)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m server
) else (
    python -m server
)
pause

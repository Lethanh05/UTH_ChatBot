@echo off
setlocal
cd /d "%~dp0"
if exist "..\.venv\Scripts\python.exe" (
    "..\.venv\Scripts\python.exe" -m uvicorn api_service:app --host 127.0.0.1 --port 8001
) else (
    python -m uvicorn api_service:app --host 127.0.0.1 --port 8001
)
pause

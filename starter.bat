@echo off
setlocal

:: Check Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found. Please install Python 3.9+ and add to PATH.
    pause
    exit /b
)

:: Auto-clear UPLOADS to save space
if exist "storage\videos\UPLOADS\" (
    echo [SYSTEM] Cleaning temporary upload folder...
    del /q "storage\videos\UPLOADS\*.*"
)

:: Dependencies
echo [SYSTEM] Preparing environment...
python -m pip install --quiet fastapi uvicorn python-multipart

:: Run
echo [INFO] UI: http://127.0.0.1:8000
start http://127.0.0.1:8000
python -m uvicorn main:app --host 0.0.0.0 --port 8000
pause

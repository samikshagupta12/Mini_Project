@echo off
title AI INTERVIEW PREPARATION SYSTEM
cls
echo ============================================================
echo   LAUNCHING AI INTERVIEW PREPARATION SYSTEM
echo ============================================================
echo.
echo   Storage: Real MongoDB (Permanent Question Bank & Accounts)
echo   Target Database: ai_interview_system
echo.

:: Ensure Local Real MongoDB (port 27017) is running if installed locally
powershell -NoProfile -Command "$tcp = Test-NetConnection -ComputerName 127.0.0.1 -Port 27017 -WarningAction SilentlyContinue; exit ([int](-not $tcp.TcpTestSucceeded))" >nul 2>&1
if %errorlevel% neq 0 (
    set "LOCAL_MONGOD=%LOCALAPPDATA%\MongoDB\mongodb-win32-x86_64-windows-8.0.4\bin\mongod.exe"
    if exist "%LOCAL_MONGOD%" (
        echo   Starting local Real MongoDB daemon on localhost:27017...
        if not exist "%LOCALAPPDATA%\MongoDB\data" mkdir "%LOCALAPPDATA%\MongoDB\data"
        if not exist "%LOCALAPPDATA%\MongoDB\log" mkdir "%LOCALAPPDATA%\MongoDB\log"
        start "" /B "%LOCAL_MONGOD%" --dbpath "%LOCALAPPDATA%\MongoDB\data" --logpath "%LOCALAPPDATA%\MongoDB\log\mongod.log" --bind_ip 127.0.0.1 --port 27017 >nul 2>&1
        timeout /t 3 /nobreak >nul
    )
)

echo   Opening Streamlit Application at http://localhost:8501...
echo   Press Ctrl + C in this terminal to stop the application.
echo ============================================================
echo.

set "PY_CMD=python"
if exist "venv\Scripts\python.exe" (
    set "PY_CMD=venv\Scripts\python.exe"
)

"%PY_CMD%" -m streamlit run app.py
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Application terminated unexpectedly.
    echo Please ensure setup.bat has been executed first.
    pause
)

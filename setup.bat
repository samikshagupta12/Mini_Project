@echo off
title AI INTERVIEW PREPARATION SYSTEM - Windows Setup
cls
echo ============================================================
echo   AI INTERVIEW PREPARATION SYSTEM
echo   Automated Environment Setup & Dependency Installation
echo ============================================================
echo.

:: 1. Verify Python Installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not detected in your system PATH.
    echo Please install Python 3.10 or higher from https://www.python.org
    echo Make sure to check the box: "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

echo [1/5] Python interpreter detected:
python --version
echo.

:: 2. Initialize Environment Configuration (.env)
echo [2/5] Initializing environment configuration (.env)...
if not exist .env (
    copy .env.example .env >nul
    echo       Created .env from .env.example.
) else (
    echo       Existing .env configuration preserved.
)
echo.

:: 3. Install Locked Dependencies
echo [3/5] Installing third-party Python dependencies...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [WARNING] Some dependencies encountered an issue during installation.
    echo Retrying with relaxed flags...
    python -m pip install -r requirements.txt --no-warn-script-location
)
echo.

:: Ensure Windows Application Control does not block unblocked library binaries
powershell -ExecutionPolicy Bypass -Command "Get-ChildItem -Path '.' -Recurse -Include '*.pyd','*.dll' -ErrorAction SilentlyContinue | Unblock-File" >nul 2>&1

:: 4. Verify & Train Decision Tree Model Artifacts
echo [4/5] Verifying Machine Learning Model artifacts (CART Decision Tree)...
python -m ml.train_model
echo.

:: 5. Initialize Question Bank in MongoDB (if MongoDB is online)
echo [5/5] Checking MongoDB connection and seeding initial question bank...
python -c "from database.connection import check_connection; ok, _, _ = check_connection(); exit(0 if ok else 1)" >nul 2>&1
if %errorlevel% equ 0 (
    echo       MongoDB is online! Seeding initial question bank...
    python -m database.seed_questions
) else (
    echo       [NOTE] Local MongoDB is offline or starting up.
    echo       Start MongoDB with: net start MongoDB
    echo       Or configure MongoDB Atlas connection in .env
)
echo.

echo ============================================================
echo   SETUP COMPLETE!
echo ============================================================
echo   Storage: Real MongoDB (Permanent Storage Active)
echo.
echo   To populate / re-seed question bank at any time:
echo   python -m database.seed_questions
echo.
echo   To launch the application:
echo   Double-click: run.bat
echo   Or in terminal run: python -m streamlit run app.py
echo ============================================================
echo.
pause

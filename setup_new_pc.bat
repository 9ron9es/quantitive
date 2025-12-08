@echo off
echo ========================================
echo Quantitive Trading Platform - Setup
echo ========================================
echo.

echo [1/6] Creating virtual environment...
python -m venv venv
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment
    echo Make sure Python is installed: python --version
    pause
    exit /b 1
)

echo [2/6] Activating virtual environment...
call venv\Scripts\activate.bat

echo [3/6] Installing dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    pause
    exit /b 1
)

echo [4/6] Creating data directories...
if not exist data mkdir data
if not exist logs mkdir logs

echo [5/6] Initializing database...
python simple_commercial_setup.py
if errorlevel 1 (
    echo WARNING: Database setup had issues, but continuing...
)

echo [6/6] Fixing admin login...
python fix_admin_login.py

echo.
echo ========================================
echo Setup Complete!
echo ========================================
echo.
echo To run the application:
echo   1. Activate venv: venv\Scripts\activate
echo   2. Run: python run.py all
echo.
echo Default login:
echo   Email: admin@quantitive.com
echo   Password: admin123
echo.
pause


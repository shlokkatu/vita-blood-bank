@echo off
title VITA BLOOD BANK - Reset Demo Data
color 0A

echo ========================================================
echo        RESET / RE-INITIALIZE DEMO DATA FOR VIVA         
echo ========================================================
echo.

cd /d "%~dp0"

if exist "venv\Scripts\activate.bat" (
    call venv\Scripts\activate.bat
)

echo Resetting and populating fresh demonstration stock and accounts...
python manage.py setup_demo_data

echo.
echo Demo data has been freshly re-initialized!
echo.
pause

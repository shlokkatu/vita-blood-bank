@echo off
title VITA BLOOD BANK - Presentation Server
color 0C

echo ========================================================
echo         VITA BLOOD BANK - PRESENTATION LAUNCHER         
echo       "Every Drop Counts, Every Life Matters."          
echo ========================================================
echo.

cd /d "%~dp0"

:: Check if virtual environment exists
if exist "venv\Scripts\activate.bat" (
    echo [1/3] Activating virtual environment (venv)...
    call venv\Scripts\activate.bat
) else (
    echo [1/3] Using system Python environment...
)

echo [2/3] Verifying database readiness...
python manage.py migrate --no-input >nul 2>&1

echo [3/3] Opening Vita Blood Bank in your browser...
timeout /t 2 /nobreak >nul
start http://127.0.0.1:8000/

echo.
echo ========================================================
echo               COLLEGE DEMO CREDENTIALS                  
echo ========================================================
echo  [1] Administrator Login:
echo      Username:  vita_admin
echo      Password:  VitaAdmin@123
echo      Admin Portal: http://127.0.0.1:8000/blood-bank/admin/dashboard/
echo.
echo  [2] Citizen / Requester Login:
echo      Username:  rahul_user
echo      Password:  VitaUser@123
echo      User Portal:  http://127.0.0.1:8000/accounts/login/
echo ========================================================
echo.
echo [SERVER IS LIVE] Keep this black window OPEN during presentation!
echo (To close when presentation is over, press Ctrl + C or close window)
echo.

python manage.py runserver
pause

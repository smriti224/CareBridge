@echo off
setlocal
cd /d "%~dp0"
echo DEMO ONLY: exposes fictional data on a trusted private Wi-Fi network over HTTP.
echo Do not use this launcher for actual patient data or expose port 8000 to the internet.
choice /M "Start a fictional Wi-Fi demo"
if errorlevel 2 exit /b 0
set "CAREBRIDGE_MODE=demo"
set "CAREBRIDGE_DB=%~dp0data\phone_demo.db"
set "CAREBRIDGE_BIND=0.0.0.0"
set "CAREBRIDGE_SECURE_COOKIE=0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" doctor.py --phone
) else (
  where py >nul 2>&1
  if errorlevel 1 (python doctor.py --phone) else (py -3 doctor.py --phone)
)
call start.bat

@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (set "PY=python") else (set "PY=py -3")
%PY% -c "import sys; assert sys.version_info >= (3,10), 'Python 3.10+ required'" || goto fail
if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
".venv\Scripts\python.exe" doctor.py
 echo.
 echo Setup complete. If OCR is missing, install Tesseract as shown above.
 echo Double-click start.bat for a local demo or start_phone_demo.bat for a private Wi-Fi demo.
 pause
 exit /b 0
:fail
 echo Setup could not finish. Check Python 3.10+ and your internet connection.
 pause
 exit /b 1

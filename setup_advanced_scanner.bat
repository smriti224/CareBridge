@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run setup.bat first to create the CareBridge environment.
  pause
  exit /b 1
)
echo Installing free optional advanced recognition engines. Internet required for installation.
echo Recommended: 64-bit Python 3.10 through 3.12.
".venv\Scripts\python.exe" -m pip install -r requirements-scanner.txt || goto fail
".venv\Scripts\python.exe" doctor.py
".venv\Scripts\python.exe" scanner_check.py || goto fail
echo Advanced scanner self-test passed. Restart CareBridge and refresh your phone.
pause
exit /b 0
:fail
echo Advanced scanner setup or self-test failed. Classic Tesseract remains available if installed.
echo Check the error above. Try 64-bit Python 3.11 or 3.12 in a fresh virtual environment if wheels are unavailable.
pause
exit /b 1

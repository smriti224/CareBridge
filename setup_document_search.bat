@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run setup.bat first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements-document-search.txt
if errorlevel 1 (
  echo PDF search setup failed. Core CareBridge still works.
  pause
  exit /b 1
)
echo Optional PDF text search is ready.
pause

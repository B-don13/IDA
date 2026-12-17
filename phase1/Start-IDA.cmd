@echo off
setlocal
cd /d "%~dp0.."
if not exist "%~dp0.venv\Scripts\python.exe" (
  py -3.12 -m venv "%~dp0.venv" || goto fail
  "%~dp0.venv\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt" || goto fail
)
"%~dp0.venv\Scripts\python.exe" -m phase1.app
exit /b %errorlevel%
:fail
echo IDA setup failed. Confirm Python 3.12 is installed and internet access is available.
pause
exit /b 1

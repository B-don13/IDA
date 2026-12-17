@echo off
setlocal
cd /d "%~dp0.."
if not exist "%~dp0.venv\Scripts\python.exe" (
  py -3.12 -m venv "%~dp0.venv" || goto fail
 )
"%~dp0.venv\Scripts\python.exe" -c "import scrapy,playwright; from importlib.metadata import version; assert version('Scrapy') == '2.19.0' and version('playwright') == '1.66.0' and version('yt-dlp') == '2026.12.12' and version('imageio-ffmpeg') == '0.6.0'" >nul 2>&1
if errorlevel 1 (
  "%~dp0.venv\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt" || goto fail
)
if /i "%~1"=="--setup-only" exit /b 0
"%~dp0.venv\Scripts\python.exe" -m phase1.app
exit /b %errorlevel%
:fail
echo IDA setup failed. Confirm Python 3.12 is installed and internet access is available.
pause
exit /b 1

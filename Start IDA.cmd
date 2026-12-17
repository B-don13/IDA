@echo off
call "%~dp0phase1\Start-IDA.cmd" %*
exit /b %errorlevel%

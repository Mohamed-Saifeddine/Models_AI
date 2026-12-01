@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0demarrer.ps1" %*
exit /b %errorlevel%

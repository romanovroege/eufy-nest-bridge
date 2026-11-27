@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer\install.ps1"
if errorlevel 1 exit /b 1
start "" wscript.exe "%~dp0OPEN.vbs"

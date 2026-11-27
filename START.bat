@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Python-omgeving ontbreekt. Start eerst INSTALLEREN.bat.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" app.py
pause

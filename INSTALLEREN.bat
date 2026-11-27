@echo off
cd /d "%~dp0"
where node >nul 2>nul || (echo Installeer Node.js 22 LTS eerst: https://nodejs.org & pause & exit /b 1)
where ffmpeg >nul 2>nul || (echo Installeer FFmpeg: winget install Gyan.FFmpeg & pause & exit /b 1)
py -3 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
call npm install --no-audit --no-fund || goto fail
echo Go2rtc controleren en indien nodig installeren...
.venv\Scripts\python.exe go2rtc_setup.py || echo Go2rtc installatie mislukt. HLS blijft beschikbaar; herstel via dashboard.
echo Klaar. Open START.bat.
pause
exit /b 0
:fail
echo Installatie mislukt. Controleer bovenstaande fout.
pause

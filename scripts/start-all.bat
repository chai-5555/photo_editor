@echo off
chcp 65001 >nul
echo [PhotoLab] Opening two windows: backend (8000) and frontend (5273)...
start "PhotoLab Backend 8000" cmd /k "%~dp0start-backend.bat"
start "PhotoLab Frontend 5273" cmd /k "%~dp0start-frontend.bat"
echo.
echo Waiting for services, browser will open in a few seconds...
timeout /t 6 /nobreak >nul
start "" http://127.0.0.1:5273/
echo.
echo If the browser did not open, visit: http://127.0.0.1:5273/
echo Close the two black windows to stop the services.
timeout /t 4 /nobreak >nul

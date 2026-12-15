@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" goto run

echo [PhotoLab] First run: creating venv and installing backend deps...
python -m venv .venv
if errorlevel 1 goto err
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 goto err

:run
cd backend
echo.
echo [PhotoLab] Backend : http://127.0.0.1:8000
echo [PhotoLab] Docs    : http://127.0.0.1:8000/docs
echo [PhotoLab] Press Ctrl+C to stop
echo.
"..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
goto :eof

:err
echo.
echo Startup failed: make sure Python 3.10+ is installed and on PATH.
pause
goto :eof

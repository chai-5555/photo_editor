@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if exist "node_modules" goto run

echo [PhotoLab] First run: installing frontend deps...
call npm install
if errorlevel 1 goto err

:run
where pnpm >nul 2>nul
if errorlevel 1 goto npmrun
call pnpm dev
goto :eof

:npmrun
call npm run dev
goto :eof

:err
echo.
echo Startup failed: make sure Node.js 18+ is installed.
pause
goto :eof

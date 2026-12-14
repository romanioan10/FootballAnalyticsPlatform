@echo off
setlocal
cd /d "%~dp0"
if not "%~1"=="" goto arguments
echo.
echo Football Analytics Platform
echo Start Docker Desktop before choosing an app action.
echo.
echo 1. Start / resume dashboards
echo 2. Start a new live match (90 events)
echo 3. Setup / rebuild and test
echo 4. Stop services (keep data)
echo 5. Show service status
echo 6. Show recent logs
echo 7. Open the presentation
echo 8. Exit
choice /c 12345678 /n /m "Choose 1-8: "
if errorlevel 8 exit /b 0
if errorlevel 7 (set "action=Presentation") else if errorlevel 6 (set "action=Logs") else if errorlevel 5 (set "action=Status") else if errorlevel 4 (set "action=Stop") else if errorlevel 3 (set "action=Setup") else if errorlevel 2 (set "action=Live") else (set "action=Start")
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run.ps1" -Action %action%
set "result=%errorlevel%"
if not "%result%"=="0" echo Action failed. Read the error above. No automatic data reset was performed.
pause
exit /b %result%
:arguments
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\run.ps1" %*
exit /b %errorlevel%

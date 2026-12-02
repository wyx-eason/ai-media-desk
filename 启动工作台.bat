@echo off
chcp 65001 >nul
cd /d "%~dp0"

for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8765 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)

where pythonw.exe >nul 2>&1
if %errorlevel%==0 (
    start "" /D "%~dp0" pythonw.exe "%~dp0engine\dashboard_server.py"
) else (
    start "" /D "%~dp0" python.exe "%~dp0engine\dashboard_server.py"
)
timeout /t 2 /nobreak >nul
start "" "http://localhost:8765"

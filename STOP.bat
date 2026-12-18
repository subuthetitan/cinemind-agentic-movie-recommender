@echo off
setlocal EnableExtensions
cd /d "%~dp0"
rem Stops ONLY the CineMind backend/frontend processes started by RUN.bat (recorded PIDs, plus listeners on 3103/8103 that belong to this folder).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop.ps1"
echo CineMind stopped.
if /i "%~1"=="nopause" exit /b 0
pause
exit /b 0

@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title CineMind - launcher
rem Usage: RUN.bat [nobrowser] [nowait] [nopause]   (double-click = no arguments: opens your browser and waits)
set "NOBROWSER=0" & set "NOWAIT=0" & set "NOPAUSE=0"
:args
if "%~1"=="" goto argsdone
if /i "%~1"=="nobrowser" set "NOBROWSER=1"
if /i "%~1"=="nowait" (set "NOWAIT=1" & set "NOPAUSE=1")
if /i "%~1"=="nopause" set "NOPAUSE=1"
shift
goto args
:argsdone

if not exist ".venv\Scripts\python.exe" goto needsetup
if not exist "frontend\dist\index.html" goto needsetup
goto ready
:needsetup
echo [info] First run: running SETUP.bat automatically ...
call "%~dp0SETUP.bat" nopause
if errorlevel 1 goto fail
:ready

set "PSARGS="
if "%NOBROWSER%"=="1" set "PSARGS=%PSARGS% -NoBrowser"
if "%NOWAIT%"=="1" set "PSARGS=%PSARGS% -NoWait"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0launch.ps1"%PSARGS%
if errorlevel 1 goto fail
echo.
echo  CineMind is running.
echo    App:  http://localhost:3103      API: http://localhost:8103/api/health
echo  The first start loads the embedding model and may take up to a minute.
echo  Stop it with STOP.bat
echo.
if "%NOPAUSE%"=="0" pause
exit /b 0

:fail
echo.
echo  CineMind did not start. Read the messages above; logs are in "%~dp0.run".
echo  If a port is busy, run STOP.bat or close the program using ports 3103 / 8103.
if "%NOPAUSE%"=="0" pause
exit /b 1

@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title CineMind - setup
rem Usage: SETUP.bat [nopause] [dev]    nopause = do not wait for a key at the end; dev = also install test/notebook tools + Playwright Chromium
set "NOPAUSE=0" & set "DEV=0"
:args
if "%~1"=="" goto argsdone
if /i "%~1"=="nopause" set "NOPAUSE=1"
if /i "%~1"=="dev" set "DEV=1"
shift
goto args
:argsdone

echo.
echo  CineMind 2.0 - one-time setup
echo  ------------------------------
echo  This creates a local Python environment (.venv), installs dependencies, builds the web UI
echo  and downloads the small embedding model (about 90 MB). The first run can take 5-15 minutes.
echo  No API key is required.
echo.

rem ---- Python 3.10+ ----
set "PY="
python -c "import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul && set "PY=python"
if not defined PY (py -3 -c "import sys; sys.exit(0 if sys.version_info>=(3,10) else 1)" >nul 2>nul && set "PY=py -3")
if not defined PY (
  echo [ERROR] Python 3.10 or newer was not found.
  echo         Install Python 3.11-3.13 from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run SETUP.bat again.
  goto fail
)
for /f "delims=" %%V in ('%PY% -c "import sys; print(sys.version.split()[0])"') do echo [ok] Python %%V ^(%PY%^)

rem ---- Node 20+ ----
where node >nul 2>nul || (echo [ERROR] Node.js was not found. Install Node.js 20 LTS or newer from https://nodejs.org/ and run SETUP.bat again. & goto fail)
where npm >nul 2>nul || (echo [ERROR] npm was not found. Reinstall Node.js from https://nodejs.org/ . & goto fail)
node -e "process.exit(Number(process.versions.node.split('.')[0])>=20?0:1)" >nul 2>nul || (echo [ERROR] Node.js 20 or newer is required. Install the current LTS from https://nodejs.org/ . & goto fail)
for /f "delims=" %%V in ('node --version') do echo [ok] Node %%V

rem ---- virtual environment + Python packages ----
if not exist ".venv\Scripts\python.exe" (
  echo [setup] Creating the Python virtual environment .venv ...
  %PY% -m venv ".venv" || (echo [ERROR] Could not create the virtual environment. & goto fail)
)
set "REQ=backend\requirements.txt"
if "%DEV%"=="1" set "REQ=backend\requirements-dev.txt"
set "HASH="
for /f "tokens=* delims=" %%H in ('certutil -hashfile "%REQ%" SHA1 ^| findstr /v ":"') do if not defined HASH set "HASH=%%H"
if not defined HASH set "HASH=nohash"
set "OLD=unset"
if exist ".venv\.req.sha1" set /p OLD=<".venv\.req.sha1"
if not "%HASH%"=="%OLD%" (
  echo [setup] Installing Python packages from %REQ% ^(torch and chromadb are large; please wait^) ...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r "%REQ%" || (echo [ERROR] pip install failed. Check your internet connection and read the messages above. & goto fail)
  >".venv\.req.sha1" echo %HASH%
  set "WARM=1"
)
if not exist ".venv\.model_ready" set "WARM=1"
if defined WARM (
  echo [setup] Downloading and caching the embedding model all-MiniLM-L6-v2 ...
  ".venv\Scripts\python.exe" "backend\scripts\warmup.py" && >".venv\.model_ready" echo ok
)
if "%DEV%"=="1" (
  echo [setup] Installing Playwright Chromium for the browser tests ...
  ".venv\Scripts\python.exe" -m playwright install chromium || echo [warn] Playwright browser install failed; unit tests still work.
)

rem ---- frontend ----
pushd "frontend"
if not exist "node_modules\vite" (
  echo [setup] Installing frontend packages ^(npm ci^) ...
  call npm ci --no-audit --no-fund || (popd & echo [ERROR] npm ci failed. & goto fail)
)
echo [setup] Building the web UI ...
call npm run build || (popd & echo [ERROR] Frontend build failed. & goto fail)
popd
if not exist "frontend\dist\index.html" (echo [ERROR] Frontend build produced no output. & goto fail)

rem ---- database ----
echo [setup] Preparing the local database ...
".venv\Scripts\python.exe" -c "import sys; sys.path.insert(0,'backend'); from app.store import Store; Store(); print('SQLite store ready (backend/.runtime/cinemind.db)')" || (echo [ERROR] Database initialisation failed. & goto fail)

echo.
echo  Setup complete. Start the app with RUN.bat
echo.
if "%NOPAUSE%"=="0" pause
exit /b 0

:fail
echo.
echo  Setup did not finish. Read the messages above, fix the problem and run SETUP.bat again.
if "%NOPAUSE%"=="0" pause
exit /b 1

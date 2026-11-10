@echo off
rem Starts the riser inspection app: double-click this file.
rem The first time it sets up the app's own Python environment, which takes
rem a few minutes. After that it starts straight away.
setlocal
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"

if not exist "%PY%" (
    echo Setting up for the first time. This takes a few minutes...
    py -3 -m venv .venv 2>nul || python -m venv .venv
    if not exist "%PY%" (
        echo.
        echo Python was not found. Install Python from python.org, tick
        echo "Add python.exe to PATH" during the install, then try again.
        pause
        exit /b 1
    )
)

rem Install what the app needs, again whenever requirements.txt changes.
fc /b requirements.txt .venv\installed-requirements.txt >nul 2>&1
if errorlevel 1 (
    echo Installing what the app needs...
    "%PY%" -m pip install --disable-pip-version-check -q -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Installing failed. Check the internet connection and try again.
        pause
        exit /b 1
    )
    copy /y requirements.txt .venv\installed-requirements.txt >nul
)

if /i "%~1"=="--setup-only" exit /b 0

"%PY%" -c "import sys; from lib.image_prep import tesseract_found; sys.exit(0 if tesseract_found() else 1)"
if errorlevel 1 (
    echo.
    echo WARNING: Tesseract OCR is not installed. Photos will not be turned
    echo upright before they are read, and sideways markings get misread.
    echo Install it first ^(see README.md^), then start the app again.
    echo.
    pause
)

if not exist ".env" (
    echo.
    echo Note: there is no .env file with the vision API key, so photos
    echo cannot be read until you add one. See README.md.
    echo.
)

echo Starting. The app opens in your browser. Keep this window open while
echo you work; closing it stops the app.
"%PY%" app.py
echo.
echo The app has stopped.
pause

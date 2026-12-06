@echo off
setlocal
cd /d "%~dp0"

title OCR Book Search - Setup

echo ========================================
echo    OCR Book Search V2.5 - Setup
echo ========================================

if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv venv
    if errorlevel 1 goto error
)

echo Installing dependencies...

"venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto error

"venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error

echo Checking dependencies...

"venv\Scripts\python.exe" -m pip check
if errorlevel 1 goto error

"venv\Scripts\python.exe" -c "import rapidfuzz, streamlit, paddleocr"
if errorlevel 1 goto error

echo OK > "venv\.setup_done"

echo ========================================
echo Setup completed successfully!
echo ========================================

exit /b 0

:error
echo Setup failed. Please check the error above.
pause
exit /b 1
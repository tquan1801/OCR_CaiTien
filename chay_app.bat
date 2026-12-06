@echo off
setlocal
cd /d "%~dp0"

title OCR Book Search V2.5 Fast

if not exist "venv\Scripts\python.exe" goto setup
if not exist "venv\.setup_done" goto setup

goto run

:setup
echo First-time setup...
call Setup.bat
if errorlevel 1 exit /b 1

:run
echo Starting OCR Book Search...

"venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501

if errorlevel 1 pause
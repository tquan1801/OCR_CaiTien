@echo off
chcp 65001 >nul
title Tim sach tu anh bia
cd /d "%~dp0"

REM ===== 1. Tim Python (uu tien 3.12, 3.11, 3.10 vi PaddlePaddle chua ho tro ban qua moi) =====
set PY=
for %%V in (3.12 3.11 3.10) do (
    if not defined PY (
        py -%%V --version >nul 2>nul && set PY=py -%%V
    )
)
if not defined PY (
    python --version >nul 2>nul && set PY=python
)
if not defined PY (
    echo Chua cai Python tren may nay.
    echo Hay cai Python 3.10 - 3.12 va TICK "Add Python to PATH", sau do chay lai file nay.
    start https://www.python.org/downloads/
    pause
    exit /b 1
)

REM ===== 2. Tao moi truong ao (chi lan dau) =====
if exist "venv\Scripts\python.exe" goto install
echo [Lan dau] Dang tao moi truong, vui long cho...
%PY% -m venv venv
if errorlevel 1 (
    echo Tao moi truong that bai.
    pause
    exit /b 1
)

REM ===== 3. Cai thu vien (chi lan dau) =====
:install
if exist "venv\.da_cai" goto env
echo [Lan dau] Dang cai thu vien, co the mat 10 - 20 phut va can ket noi mang...
"venv\Scripts\python.exe" -m pip install --upgrade pip
"venv\Scripts\python.exe" -m pip install -r requirements-app.txt
if errorlevel 1 (
    echo Cai thu vien that bai. Kiem tra ket noi mang roi chay lai file nay.
    pause
    exit /b 1
)
echo ok> "venv\.da_cai"

REM ===== 4. API key Serper (chi lan dau) =====
:env
if exist ".env" goto streamlit_cfg
echo.
echo Chua co API key Serper (de tim tren Google). Lay key mien phi tai https://serper.dev
echo De trong va nhan Enter neu chi muon dung phan nhan dien chu (OCR).
set KEY=
set /p KEY=Dan SERPER_API_KEY vao day: 
if "%KEY%"=="" goto streamlit_cfg
>.env echo SERPER_API_KEY=%KEY%

REM ===== 5. Tranh Streamlit hoi email o lan chay dau =====
:streamlit_cfg
set CRED=%USERPROFILE%\.streamlit\credentials.toml
if exist "%CRED%" goto run
mkdir "%USERPROFILE%\.streamlit" 2>nul
>"%CRED%" echo [general]
>>"%CRED%" echo email = ""

REM ===== 6. Chay ung dung =====
:run
echo.
echo Dang mo ung dung, trinh duyet se tu bat len.
echo (Lan dau mo OCR can tai mo hinh nen se cham. Dong cua so nay de tat ung dung.)
"venv\Scripts\python.exe" -m streamlit run app.py --browser.gatherUsageStats false
pause

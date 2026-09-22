@echo off
title Claude Certification - Intelligent Learning Assist
color 0B
cls

echo.
echo  ================================================================
echo   Claude Certification - Intelligent Learning Assist - Launcher
echo  ================================================================
echo.

REM ---- Set working directory to where this script lives ----
cd /d "%~dp0"

REM ---- Check Python ----
echo  [1/5] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    color 0C
    echo.
    echo  ERROR: Python is not installed or not in PATH.
    echo.
    echo  Download Python from: https://www.python.org/downloads/
    echo  IMPORTANT: Check "Add Python to PATH" during install.
    echo.
    pause
    exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo        Python %PYVER% found.

REM ---- Check required files ----
echo  [2/5] Checking files...
if not exist "claude-certification.yaml" (
    color 0C
    echo  ERROR: claude-certification.yaml not found!
    pause
    exit /b 1
)
if not exist "claude_mcq_quiz.py" (
    color 0C
    echo  ERROR: claude_mcq_quiz.py not found!
    pause
    exit /b 1
)
if not exist "requirements.txt" (
    color 0C
    echo  ERROR: requirements.txt not found!
    pause
    exit /b 1
)
echo        All files OK.

REM ---- Create virtual environment ----
echo  [3/5] Setting up virtual environment...
if not exist "venv" (
    echo        Creating new virtual environment...
    python -m venv venv
    if errorlevel 1 (
        color 0C
        echo  ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo        Virtual environment created.
) else (
    echo        Virtual environment exists.
)

REM ---- Use the venv Python directly (activation may break if venv was moved) ----
echo  [4/5] Installing dependencies...
set "VENV_PY=venv\Scripts\python.exe"
if not exist "%VENV_PY%" (
    color 0C
    echo  ERROR: venv\Scripts\python.exe not found.
    pause
    exit /b 1
)

REM Check if streamlit is installed in venv
"%VENV_PY%" -c "import streamlit" >nul 2>&1
if errorlevel 1 (
    echo        First-time install - this may take a minute...
    "%VENV_PY%" -m pip install -r requirements.txt -q
    if errorlevel 1 (
        color 0C
        echo  ERROR: Failed to install dependencies.
        pause
        exit /b 1
    )
    echo        Dependencies installed.
) else (
    echo        Dependencies ready.
)

REM ---- Launch app ----
echo  [5/5] Launching app...
echo.
echo  ================================================================
echo   App is starting - your browser will open automatically.
echo   If it doesn't, go to: http://localhost:8501
echo.
echo   Enter your API key in the app when prompted (PORTKEY_API_KEY
echo   and MY_MODEL).
echo   Press Ctrl+C in this window to stop the app.
echo  ================================================================
echo.

REM Auto-open browser after a delay using PowerShell (reliable on Windows)
start "" powershell -WindowStyle Hidden -Command "Start-Sleep -Seconds 4; Start-Process 'http://localhost:8501'"

REM Run Streamlit
"%VENV_PY%" -m streamlit run claude_mcq_quiz.py --server.headless true

REM If Streamlit exits, pause so user can see errors
echo.
echo  App has stopped.
pause

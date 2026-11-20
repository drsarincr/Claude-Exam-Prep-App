@echo off
cd /d "%~dp0"
if exist venv\Scripts\python.exe (
  set PY=venv\Scripts\python.exe
) else (
  set PY=python
)
start "" powershell -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://localhost:8501'"
"%PY%" -m streamlit run app.py --server.headless true
pause

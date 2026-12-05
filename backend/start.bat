@echo off
cd /d "%~dp0"
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5000"
venv\Scripts\python run.py
pause
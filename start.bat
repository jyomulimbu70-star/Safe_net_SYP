@echo off
cd /d "%~dp0backend"

if not exist venv\Scripts\python.exe (
  echo First-time setup, please wait...
  py -m venv venv
  venv\Scripts\python -m pip install -r requirements.txt
)
if not exist .env copy .env.example .env >nul
if not exist safenet.db venv\Scripts\python seed.py

start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5000"
venv\Scripts\python run.py
pause
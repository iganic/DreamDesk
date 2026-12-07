@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
if not exist venv (
  echo Создаю окружение...
  %PY% -m venv venv
)
call venv\Scripts\activate.bat
pip install -q -r requirements.txt
python dreamdesk.py

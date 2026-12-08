@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py) || (set PY=python)
if not exist venv (
  echo Создаю окружение...
  %PY% -m venv venv
)
call venv\Scripts\activate.bat
echo Устанавливаю библиотеки...
pip install -q -r requirements.txt pyinstaller
python make_icon.py
echo Собираю DreamDesk.exe ...
pyinstaller --noconfirm --clean --windowed --name DreamDesk --icon icon.ico --collect-all faster_whisper --collect-all ctranslate2 --collect-all keyring --collect-all qtawesome dreamdesk.py
if exist dist\DreamDesk\DreamDesk.exe (
  echo.
  echo ГОТОВО: dist\DreamDesk\DreamDesk.exe
  echo Теперь откройте installer.iss в Inno Setup и нажмите Compile.
) else (
  echo.
  echo Что-то пошло не так - пришлите скриншот этого окна.
)
pause

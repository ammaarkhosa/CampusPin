@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
py -3.13 -m venv .venv 2>nul && goto install
py -3.12 -m venv .venv 2>nul && goto install
python -c "import sys; sys.exit(sys.version_info[:2] not in ((3,12),(3,13)))" || goto missing
python -m venv .venv || goto failed
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
".venv\Scripts\python.exe" -m flask --app app init-db || goto failed
if /i "%~1"=="/demo" (
    ".venv\Scripts\python.exe" -m flask --app app seed-demo || goto failed
)
echo Setup complete. Double-click start.bat to open CampusPin.
exit /b 0
:missing
echo Install Python 3.12 or 3.13 with pip and enable its PATH option.
:failed
echo Setup did not finish. See the error above.
pause
exit /b 1

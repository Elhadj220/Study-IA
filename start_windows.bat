@echo off
setlocal
cd /d "%~dp0"
if not exist venv\Scripts\python.exe py -3 -m venv venv
call venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python manage.py migrate

where npm >nul 2>nul
if %errorlevel%==0 (
    if not exist node_modules call npm install
    call npm run build:css
) else (
    echo npm introuvable : le CSS deja present dans static\dist\app.css sera utilise.
)

echo.
echo AI Study Coach est pret : http://127.0.0.1:8000/
python manage.py runserver

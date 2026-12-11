@echo off
setlocal
cd /d "%~dp0\.."

if not exist ".venv" (
    python -m venv .venv
)
call .venv\Scripts\activate.bat

python -m pip install --upgrade pip
pip install -r requirements.txt -r requirements-dev.txt

pyinstaller --noconfirm --clean packaging\hextech_aram_helper.spec

echo.
echo Build complete: dist\HextechAramHelper\HextechAramHelper.exe
endlocal

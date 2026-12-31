@echo off
cd /d "%~dp0"
py -3 -V >nul 2>&1
if not errorlevel 1 (
    py -3 -u smeny.py
    goto hotovo
)
python -V >nul 2>&1
if not errorlevel 1 (
    python -u smeny.py
    goto hotovo
)
echo Chybi Python 3. Zkontroluj instalaci a PATH.
pause
exit /b 1
:hotovo
if errorlevel 1 pause

@echo off
setlocal
cd /d "%~dp0" || goto fail
if exist ".venv\Scripts\python.exe" goto ready
where py >nul 2>nul
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
:ready
set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" goto fail
"%PYTHON_EXE%" -c "import tkinter" || goto fail
"%PYTHON_EXE%" -m pip install --no-index --find-links=wheels -r requirements.txt || goto fail
"%PYTHON_EXE%" pc\app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python 3, pip and Tkinter.
pause
exit /b 1

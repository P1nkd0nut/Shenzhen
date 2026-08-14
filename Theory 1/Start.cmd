@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE=.venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" (
    echo [Setup] Creating the local Python environment...
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3.11 -m venv .venv 2>nul
        if errorlevel 1 py -3 -m venv .venv
    )
    "%PYTHON_EXE%" -m pip install -r requirements.txt
)

if not exist "%PYTHON_EXE%" (
    echo [Error] Python 3.11 or newer is required.
    exit /b 1
)

if not defined AGENT_MODE set AGENT_MODE=demo

echo [Start] Runtime mode: %AGENT_MODE%
echo [Start] Open http://127.0.0.1:8000 in a browser.
"%PYTHON_EXE%" -m uvicorn agent-backend.main:app --host 127.0.0.1 --port 8000
exit /b %ERRORLEVEL%

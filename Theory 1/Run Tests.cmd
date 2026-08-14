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
)

if not exist "%PYTHON_EXE%" (
    echo [Error] Python 3.11 or newer is required.
    exit /b 1
)

echo [Setup] Installing pinned dependencies...
"%PYTHON_EXE%" -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

echo [Test] Running the complete Assignment 1 suite...
"%PYTHON_EXE%" -m pytest -q
set "TEST_EXIT=%ERRORLEVEL%"

if "%TEST_EXIT%"=="0" (
    echo [Pass] All Assignment 1 tests passed.
) else (
    echo [Fail] One or more tests failed.
)
exit /b %TEST_EXIT%

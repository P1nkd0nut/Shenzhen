@echo off
setlocal
cd /d "%~dp0"

if not exist "%~dp0runtime\launcher.ps1" (
  echo.
  echo [ERROR] Cannot start CampusBot.
  echo.
  echo This folder is missing the official runtime:
  echo   runtime\launcher.ps1
  echo   runtime\python
  echo   runtime\ollama
  echo   models
  echo.
  echo The assignment source in CampusBot\ is present, but the offline
  echo Windows package was not fully copied.
  echo.
  echo Fix:
  echo   1. Find the original CampusBot-Offline-Windows-x64.zip from the course.
  echo   2. Extract the WHOLE zip, not just the CampusBot source folder.
  echo   3. Copy these two folders into THIS directory:
  echo        runtime
  echo        models
  echo   4. Double-click Start CampusBot.cmd again.
  echo.
  echo Do not run the project from inside the zip preview window.
  echo.
  pause
  exit /b 1
)

"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0runtime\launcher.ps1"
if errorlevel 1 (
  echo.
  echo CampusBot did not start correctly. Review the message above.
  pause
)
endlocal

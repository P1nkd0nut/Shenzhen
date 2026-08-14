@echo off
setlocal
cd /d "%~dp0"

if not exist "%~dp0runtime\run_tests.ps1" (
  echo.
  echo [ERROR] Cannot run the official test launcher.
  echo Missing: runtime\run_tests.ps1
  echo.
  echo Copy the official runtime folder from CampusBot-Offline-Windows-x64.zip
  echo into this directory, then try again.
  echo.
  pause
  exit /b 1
)

"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0runtime\run_tests.ps1"
if errorlevel 1 (
  echo.
  echo One or more tests failed. Review the output above.
)
pause
endlocal

@echo off
setlocal
set "SCRIPT=%~dp0tools\generate_build_locks.ps1"
if not exist "%SCRIPT%" (
  echo Build-lock generator was not found: "%SCRIPT%"
  pause
  exit /b 2
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" %*
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
  echo Failed to generate dependency lock files. Exit code: %RESULT%
  pause
)
exit /b %RESULT%

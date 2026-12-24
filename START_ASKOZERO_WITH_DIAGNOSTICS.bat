@echo off
setlocal
set "SCRIPT=%~dp0START_ASKOZERO_WITH_DIAGNOSTICS.ps1"
if not exist "%SCRIPT%" (
  echo ASKOZERO diagnostics script was not found: "%SCRIPT%"
  pause
  exit /b 2
)
start "ASKOZERO AI Hub - Live Diagnostics" powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%"
exit /b 0

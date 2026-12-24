@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title ASKOZERO AI Hub 0.9.9 - Windows release build
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\build_release.ps1"
set "BUILD_EXIT=%ERRORLEVEL%"
if not "%BUILD_EXIT%"=="0" (
  echo.
  echo ASKOZERO build failed. Review the error message above.
  if not defined GITHUB_ACTIONS pause
)
exit /b %BUILD_EXIT%

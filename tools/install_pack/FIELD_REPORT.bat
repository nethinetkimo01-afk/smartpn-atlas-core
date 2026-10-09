@echo off
rem ASCII only on purpose (Traditional-Chinese Windows reads .bat files with cp950 and would run Chinese text as commands).
rem Run ONCE after INSTALL_129.bat finished. Collects the facts only the real machine can show and saves them as one file.
setlocal
set "ROOT=C:\SmartPN"
if defined SMARTPN_ROOT set "ROOT=%SMARTPN_ROOT%"
title SmartPN field report
if not exist "%ROOT%\python\python.exe" (
  echo [X] SmartPN is not installed on this computer. Nothing to report.
  if not defined SMARTPN_DRILL pause
  exit /b 2
)
if defined SMARTPN_DRILL goto run
net session >nul 2>&1
if errorlevel 1 (
  echo Asking Windows for administrator rights. Click "Yes" on the next window.
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b 0
)
:run
"%ROOT%\python\python.exe" "%~dp0installer\field_report.py"
set RC=%ERRORLEVEL%
if not defined SMARTPN_DRILL (
  echo.
  pause
)
exit /b %RC%

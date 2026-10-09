@echo off
rem ======================================================================
rem  SmartPN IE system - one-click installer for ME129
rem  THIS FILE IS PURE ASCII ON PURPOSE: on a zh-TW (cp950) Windows, any
rem  non-ASCII text in a .bat is parsed as COMMANDS (that was the July failure).
rem  All Chinese text lives in the operation card, never in this file.
rem ======================================================================
setlocal
if defined SMARTPN_DRILL goto :go
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo Asking for administrator permission. Please click Yes in the window that appears.
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b 0
)
:go
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
"%~dp0payload\python\python.exe" "%~dp0installer\install_129.py"
set "RC=%errorlevel%"
echo.
if "%RC%"=="0" (
  echo Finished. Press any key to close this window.
) else (
  echo NOT finished. Take a photo of this whole window, then press any key to close.
)
if not defined SMARTPN_DRILL pause >nul
exit /b %RC%

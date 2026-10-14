@echo off
rem ======================================================================
rem  SmartPN IE system - START-SERVICE helper for ME129 (double-click this file).
rem  PURE ASCII ON PURPOSE: on a zh-TW (cp950) Windows any non-ASCII text in a
rem  .bat is parsed as COMMANDS. All Chinese text is printed by python (UTF-8).
rem  It starts the service with the existing start chain (start.bat), then checks port 5000.
rem ======================================================================
setlocal
cd /d "%~dp0"
chcp 65001 >nul 2>&1
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"
set "BOOTPY="
where python >nul 2>&1 && set "BOOTPY=python"
if not defined BOOTPY (
  where py >nul 2>&1 && set "BOOTPY=py -3"
)
if not defined BOOTPY (
  echo.
  echo [X] No python found on PATH. Nothing was changed.
  echo [X] Photograph this whole window and send it to the hub.
  if not defined ONECLICK_NO_PAUSE pause
  exit /b 2
)
%BOOTPY% "%~dp0start_service.py"
set "RC=%errorlevel%"
echo.
if "%RC%"=="0" (
  echo Done. Press any key to close this window.
) else (
  echo Service did NOT start. Photograph this whole window, then press any key to close.
)
if not defined ONECLICK_NO_PAUSE pause >nul
exit /b %RC%

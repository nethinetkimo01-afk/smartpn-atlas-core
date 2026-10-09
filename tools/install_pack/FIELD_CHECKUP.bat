@echo off
rem ASCII only on purpose (Traditional-Chinese Windows reads .bat files with cp950 and would run Chinese text as commands).
rem PRE-INSTALL CHECK-UP: installs nothing, stops nothing. Run it ONCE on the real machine BEFORE INSTALL_129.bat.
setlocal
title SmartPN pre-install check-up
set "HERE=%~dp0"
if defined SMARTPN_DRILL goto run
net session >nul 2>&1
if errorlevel 1 goto elevate
goto run
:elevate
echo Asking Windows for administrator rights. Click "Yes" on the next window.
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b 0
:run
set "PY=%HERE%payload\python\python.exe"
if not exist "%PY%" goto trysystem
"%PY%" --version >nul 2>&1
if errorlevel 1 goto trysystem
goto go
:trysystem
echo [WARN] The python inside the package cannot run here (or is missing). Trying a python installed on this computer.
echo        The check-up will report this as a FAIL in item 7.
where python >nul 2>&1
if errorlevel 1 goto trypy
set "PY=python"
goto go
:trypy
where py >nul 2>&1
if errorlevel 1 goto nopython
set "PY=py -3"
goto go
:nopython
echo [FAIL] No python can run on this computer, so the check-up program itself cannot start.
echo        That is already a finding: the package python is blocked or missing and there is no other python.
echo        Take a photo of this whole window and send it to Jim.
if not defined SMARTPN_DRILL pause
exit /b 3
:go
%PY% "%HERE%installer\field_checkup.py"
set RC=%ERRORLEVEL%
if not defined SMARTPN_DRILL (
  echo.
  pause
)
exit /b %RC%

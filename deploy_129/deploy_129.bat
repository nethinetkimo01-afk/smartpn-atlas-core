@echo off
REM ============================================================================
REM  deploy_129.bat - ME129 self-contained installer (double-click this file).
REM
REM  ASCII-ONLY BY DESIGN (root cause fix, 2026-07-24):
REM    ME129 is a Traditional-Chinese (cp950) Windows. A .bat that contains
REM    Chinese bytes gets mis-parsed by cmd -> Chinese "lines" run as commands
REM    ("... is not recognized as an internal or external command"). So this
REM    file has ZERO non-ASCII bytes and is codepage-independent. All human
REM    text (Chinese) is printed by python (UTF-8) and lives in OPERATIONS_129.md.
REM
REM  SELF-CONTAINED: the approved release code ships inside the pack
REM    (tree\ folder, no git history). Install needs NO network, NO GitHub login, NO
REM    credential. Credentials only affect the *nightly auto-update* later.
REM ============================================================================
setlocal
cd /d "%~dp0"

REM Use UTF-8 console codepage so python's Chinese output renders (not garbled).
chcp 65001 >nul 2>&1

set "PACKDIR=%~dp0"
set "LOGFILE=%~dp0deploy_129_last_run.log"

echo.
echo   deploy_129 - ME129 self-contained installer
echo   Fully automatic. No questions. Wait for the last line: [OK] / [!] / [X].
echo   Human-readable guide (Chinese): OPERATIONS_129.md next to this file.
echo   Full log: %LOGFILE%
echo.

REM -- find a python that can run the driver (stdlib only) --
set "BOOTPY="
where python >nul 2>&1 && set "BOOTPY=python"
if not defined BOOTPY (
  where py >nul 2>&1 && set "BOOTPY=py -3"
)
if not defined BOOTPY (
  echo [X] No python found on PATH. Nothing was changed. Photograph and report.
  echo [X] No python found.> "%LOGFILE%"
  pause
  exit /b 2
)

REM -- one command, fully automatic (python prints Chinese via UTF-8) --
%BOOTPY% "%PACKDIR%_pack_main.py" --log "%LOGFILE%"

REM -- tri-state dispatch (order matters: errorlevel N means ">= N") --
if errorlevel 3 goto :done_partial
if errorlevel 1 goto :failed

echo.
echo  ============================================================
echo   [OK] Done. System is on the approved release and running.
echo   [OK] Daily backup + nightly auto-update schedules registered.
echo   [OK] Update key was pressed once by the script and verified.
echo        See OPERATIONS_129.md (Chinese) for what this means.
echo  ============================================================
echo.
pause
exit /b 0

:done_partial
echo.
echo  ============================================================
echo   [OK] Main work succeeded. System is on the new version and usable.
echo   [!]  One follow-up step did not fully pass (schedule or update-key).
echo        This is NOT a failure. Code/DB/service are on the new version.
echo   Do: keep using the system; photograph the window; report.
echo   Do NOT press again; do NOT edit any config file.
echo   See OPERATIONS_129.md (Chinese) for details.
echo  ============================================================
echo.
pause
exit /b 3

:failed
echo.
echo  ============================================================
echo   [X] Not successful. System was auto-restored to the pre-install state
echo       (restore assertions are shown above in the window).
echo   Do NOT improvise, do NOT press again:
echo     1. Photograph the whole window (or send %LOGFILE%)
echo     2. Report and wait for instructions.
echo   See OPERATIONS_129.md (Chinese) for details.
echo  ============================================================
echo.
pause
exit /b 1

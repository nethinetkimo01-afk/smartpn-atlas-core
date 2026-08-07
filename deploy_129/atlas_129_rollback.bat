@echo off
REM ============================================================================
REM  atlas_129_rollback.bat - ME129 one-line rollback (129_CUTOVER_PLAN part 3).
REM
REM  USAGE:  atlas_129_rollback.bat atlas_129_20260807_0830_bd5c412.zip
REM          (file NAME only - the three backup sites are searched for you)
REM
REM  ASCII-ONLY BY DESIGN - same reason as deploy_129.bat: ME129 is a
REM  Traditional-Chinese (cp950) Windows and a .bat holding Chinese bytes gets
REM  mis-parsed by cmd, so every Chinese line would be executed as a command.
REM  All human text (Chinese) is printed by python in UTF-8.
REM
REM  INSTALLED TO D:\atlas_129_rollback.bat by the deploy pack, so the operator
REM  types one line and never has to remember a path.
REM ============================================================================
setlocal
cd /d "%~dp0"

chcp 65001 >nul 2>&1

set "LOGFILE=%~dp0atlas_129_rollback_last_run.log"

if "%~1"=="" (
  echo.
  echo   [X] Missing argument: the backup FILE NAME.
  echo.
  echo   Example:
  echo     atlas_129_rollback.bat atlas_129_20260807_0830_bd5c412.zip
  echo.
  echo   The three backup sites are searched automatically:
  echo     D:\atlas_backup\
  echo     D:\smartpn-secrets\backup\129\
  echo     D:\atlas_backup_129\
  echo.
  pause
  exit /b 2
)

set "BOOTPY="
where python >nul 2>&1 && set "BOOTPY=python"
if not defined BOOTPY (
  where py >nul 2>&1 && set "BOOTPY=py -3"
)
if not defined BOOTPY (
  echo [X] No python found on PATH. Nothing was changed. Photograph and report.
  pause
  exit /b 2
)

echo.
echo   atlas_129_rollback - restoring from %~1
echo   Full log: %LOGFILE%
echo.

%BOOTPY% "%~dp0_rollback_129.py" "%~1" > "%LOGFILE%" 2>&1
type "%LOGFILE%"

if errorlevel 2 goto :aborted
if errorlevel 1 goto :partial

echo.
echo  ============================================================
echo   [OK] Rollback complete. DB and code are back on the backup.
echo        The sha and the ie_process row count are printed above.
echo  ============================================================
echo.
pause
exit /b 0

:partial
echo.
echo  ============================================================
echo   [!]  DATA WAS RESTORED, but the service did not come up.
echo        Your data is safe. Do NOT run this again.
echo        Photograph the whole window (or send %LOGFILE%) and report.
echo  ============================================================
echo.
pause
exit /b 1

:aborted
echo.
echo  ============================================================
echo   [X] Aborted BEFORE changing anything (see the [X] line above).
echo       Nothing was restored; the system is exactly as it was.
echo       Photograph the whole window (or send %LOGFILE%) and report.
echo  ============================================================
echo.
pause
exit /b 2

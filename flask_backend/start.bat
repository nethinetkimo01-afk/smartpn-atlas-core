@echo off
cd /d "%~dp0.."
REM serve.py = waitress(threads=8), replaces app.py dev server (see test_output\ie_stress_waitress.md)
REM
REM R7 (cp950) NOTE -- THIS FILE MUST STAY PURE ASCII.
REM cmd.exe parses .bat bytes in the OEM codepage (950 on the zh-TW floor); any
REM Chinese here would be mangled at PARSE time, not just on screen. Explanations
REM in Chinese live in watchdog.py / serve.py (UTF-8), which cmd never parses.
REM
REM ---------------------------------------------------------------------------
REM  ATLAS_PORT MUST BE EXPLICIT (fixed 2026-08-03, Q-A item 5)
REM ---------------------------------------------------------------------------
REM  Was: both launch lines used a bare interpreter with no env at all.
REM  watchdog.py does PORT = int(os.environ.get('ATLAS_PORT','5000')), so a
REM  watchdog started by this file ALWAYS watched 5000 regardless of which port
REM  the service was actually on.
REM  (Do NOT write the words interpreter+script together in these comments:
REM   deploy_129\_deploy_129.py::detect_interpreter regex-scans this file for the
REM   launch line and would latch onto a comment instead of the real command.)
REM
REM  Two things went wrong because of that, both observed on 2026-08-03:
REM    1. On a drill site (SIM_PORT 5797) the installer-started watchdog watched
REM       5000, so it never rescued the real service -- scenario e-2 "the service
REM       comes back by itself" only ever passed through the FALLBACK path.
REM    2. Worse, it saw 5000 down and started the service THERE -- 5000 is the
REM       production port on this floor. Leftover PIDs 1488/1608 pointing at the
REM       drill site were found listening on 0.0.0.0:5000.
REM
REM  Fix: pin ATLAS_PORT here and pass it down explicitly. 5000 is the correct
REM  production value on the 129 floor; a drill/sandbox overrides it by setting
REM  ATLAS_PORT before calling this file (the `if not defined` keeps that working).
REM  watchdog.py additionally passes its own ATLAS_PORT down to the serve.py it
REM  restarts, so "watchdog guards A while the service listens on B" cannot happen.
if not defined ATLAS_PORT set "ATLAS_PORT=5000"
REM  IE spec source (2026-10-15 defect 5): if nobody set ATLAS_IE_SPEC_XLSX, use <root>\spec\IE_spec_Jim.xlsx
REM  so that this launcher reads the same file as boot.py does. Never fall back to a dev-machine path.
if not defined ATLAS_IE_SPEC_XLSX if exist "%CD%\spec\IE_spec_Jim.xlsx" set "ATLAS_IE_SPEC_XLSX=%CD%\spec\IE_spec_Jim.xlsx"
echo [start.bat] ATLAS_IE_SPEC_XLSX=%ATLAS_IE_SPEC_XLSX%
echo [start.bat] ATLAS_PORT=%ATLAS_PORT%
start "" /min cmd /c "set ATLAS_PORT=%ATLAS_PORT%& python flask_backend\serve.py >> flask_backend\flask_boot.log 2>&1"
timeout /t 5 /nobreak >nul
start "" /min cmd /c "set ATLAS_PORT=%ATLAS_PORT%& python flask_backend\watchdog.py >> flask_backend\watchdog.log 2>&1"

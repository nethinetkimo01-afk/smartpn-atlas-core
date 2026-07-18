@echo off
REM ============================================================================
REM  finish_129.bat — ME129 收官包：現場唯一要執行的東西。
REM
REM  Jim 的動作只有一個：**對這個檔案按兩下（不要用「以系統管理員身分執行」）**，然後等。
REM  看到綠字 [OK] 收官成功 = 好了。看到 [X] = 停，拍照回報，不要按第二次。
REM
REM  ★為什麼是雙擊、不是提權（實得 2026-07-18）：129 的提權路徑死於首命令 WinError 2；
REM    雙擊免提權才是這台唯一走得通的姿勢。備份排程也因此不帶 /rl highest（它不需要提權）。
REM  ★為什麼是 cmd 不是 PowerShell（R7）：PowerShell 的 > 會把記錄檔寫成 UTF-16，
REM    129 是 cp950，那份記錄檔貼回來會是亂碼。
REM  ★驅動 _finish_129.py 只用標準庫（不 import flask）——它必須在依賴狀態未知的機器上跑得起來。
REM ============================================================================
setlocal
cd /d "%~dp0"

set "PACKDIR=%~dp0"
set "LOGFILE=%~dp0finish_129_last_run.log"

echo.
echo   finish_129 — ME129 收官包（橋到已修版 + 每日備份排程 + 更新鍵驗證）
echo   全自動。中途不會問你任何問題。請等到最後一行出現 [OK] 或 [X]。
echo   ★請直接雙擊本檔，不要用「以系統管理員身分執行」。
echo   完整記錄會存到：%LOGFILE%
echo.

REM ── 找一支能跑驅動的 python（只需標準庫）──────────────────────────────────
set "BOOTPY="
where python >nul 2>&1 && set "BOOTPY=python"
if not defined BOOTPY (
  where py >nul 2>&1 && set "BOOTPY=py -3"
)
if not defined BOOTPY (
  echo [X] 這台找不到 python（PATH 上沒有 python，也沒有 py 啟動器）。
  echo     收官中止 —— 什麼都還沒動。請拍照回報。
  echo [X] 找不到 python，收官中止。> "%LOGFILE%"
  pause
  exit /b 2
)

REM ── 一條命令，全自動 ────────────────────────────────────────────────────────
REM ★不用 `| tee`：cmd 管線會把 errorlevel 換成管線最後一段的（tee 永遠成功）→ 失敗被讀成成功。
%BOOTPY% "%PACKDIR%_finish_129.py" --log "%LOGFILE%"

REM ── 三態分流（順序不可調換：`if errorlevel N` 是「>= N」）──────────────────
if errorlevel 3 goto :done_partial
if errorlevel 1 goto :failed

echo.
echo  ============================================================
echo   [OK] 收官成功。系統已在**已修版**上跑，可以照常使用。
echo   [OK] 更新鍵已由腳本真的按過一次並驗過，回「已是最新」。
echo   [OK] 每日備份排程已註冊並驗過（Atlas 每日備份，每天 02:00）。
echo  ============================================================
echo.
pause
exit /b 0

:done_partial
echo.
echo  ============================================================
echo   [OK] 已橋到已修版、系統在新版上跑，可以照常使用。
echo.
echo   [!] 但「每日備份排程」或「更新鍵驗證」這次沒有全過（原因見上方畫面）。
echo       這**不是**收官失敗，也**不是**系統壞了 —— 程式碼、資料庫、服務都在新版上。
echo.
echo   ★請照做：
echo     1. 照常使用系統（可以用，沒有壞）
echo     2. 拍照整個視窗（或把 %LOGFILE% 整份傳回）並回報
echo     3. 不要再按第二次 finish_129.bat，也不要自己去改任何設定檔
echo  ============================================================
echo.
pause
exit /b 3

:failed
echo.
echo  ============================================================
echo   [X] 收官沒有成功。
echo   系統已自動回到進場前的狀態（畫面上方有還原斷言的結果）。
echo.
echo   ★請照做，不要臨場補救、不要再按第二次：
echo     1. 拍照整個視窗（或把 %LOGFILE% 整份傳回）
echo     2. 回報後等指示
echo  ============================================================
echo.
pause
exit /b 1

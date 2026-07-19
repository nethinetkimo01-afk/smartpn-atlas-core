@echo off
REM ============================================================================
REM  nightly_update.bat — D-48 每晚自動更新排程的執行體（schtask /tr 指向本檔）。
REM
REM  由 schtask「SmartPN 每晚自動更新」每日固定時段觸發，以**現場使用者**身分
REM  （/ru <user> /it，非 SYSTEM）執行。內容＝走完整安全鏈（nightly_update.py --run）：
REM    發佈閘 → 備份+驗份 → pull 已核可 release → migrate → 開機守門 → 重啟 → 健康頁；
REM    任一步失敗自動回滾+紅字；已是最新→no-op。成功/失敗/no-op 都寫自檢頁。
REM
REM  ★cmd 不是 PowerShell（R7）：PowerShell 的 > 會把記錄檔寫成 UTF-16，129 是 cp950 會亂碼。
REM  ★不用 `| tee`：cmd 管線會把 errorlevel 換成管線最後一段的退出碼 → 失敗被讀成成功。
REM  ★非互動 git 由 release_gate._git 保證（GIT_TERMINAL_PROMPT=0 + GCM 非互動）；
REM    本檔額外設 GIT_TERMINAL_PROMPT=0 當第二道保險（取不到憑證→乾淨失敗、零彈窗）。
REM ============================================================================
setlocal
cd /d "%~dp0"

set "GIT_TERMINAL_PROMPT=0"
set "GCM_INTERACTIVE=Never"
set "LOGFILE=%~dp0nightly_update_last_run.log"

REM ── 找服務用的那支 python（現場 start.bat 用裸 python；這裡沿用同一解析順序）──
set "NPY="
where python >nul 2>&1 && set "NPY=python"
if not defined NPY (
  where py >nul 2>&1 && set "NPY=py -3"
)
if not defined NPY (
  echo [X] 找不到 python，每晚更新中止（什麼都沒動）。> "%LOGFILE%"
  exit /b 2
)

%NPY% "%~dp0nightly_update.py" --run >> "%LOGFILE%" 2>&1
exit /b %errorlevel%

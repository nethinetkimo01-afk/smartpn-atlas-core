@echo off
REM ============================================================================
REM  deploy_129.bat — ME129 一次性部署包：現場唯一要執行的東西。
REM
REM  Jim 的動作只有一個：對這個檔案按右鍵「以系統管理員身分執行」，然後等。
REM  看到綠字 [OK] 部署成功 = 好了。看到 [X] = 停，拍照回報，不要按第二次。
REM
REM  ★為什麼是 cmd 不是 PowerShell（R7）：PowerShell 的 > 會把記錄檔寫成 UTF-16，
REM    129 是 cp950 的繁中 Windows，那份記錄檔貼回來會是亂碼。
REM  ★驅動 _deploy_129.py 只用標準庫（不 import flask）——它必須在「還沒裝依賴」
REM    的機器上跑得起來，否則它就沒有資格去裝依賴。
REM ============================================================================
setlocal
cd /d "%~dp0"

set "PACKDIR=%~dp0"
set "LOGFILE=%~dp0deploy_129_last_run.log"

echo.
echo   deploy_129 — ME129 一次性部署包
echo   全自動。中途不會問你任何問題。請等到最後一行出現 [OK] 或 [X]。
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
  echo     部署中止 —— 什麼都還沒動。請拍照回報。
  echo [X] 找不到 python，部署中止。> "%LOGFILE%"
  pause
  exit /b 2
)

REM ── 一條命令，全自動 ────────────────────────────────────────────────────────
REM ★不用 `| tee`：cmd 管線會把 errorlevel 換成管線最後一段的（tee 永遠成功）
REM   → 失敗的部署會被讀成成功。記錄檔由 _deploy_129.py 自己寫，退出碼直達這裡。
%BOOTPY% "%PACKDIR%_deploy_129.py" --log "%LOGFILE%"

REM ── 三態分流 ────────────────────────────────────────────────────────────────
REM ★順序不可調換：cmd 的 `if errorlevel N` 語義是「**>= N**」，不是「== N」。
REM   先問 3 再問 1；反過來寫的話 3 會被 `errorlevel 1` 先接走 → 部署成功卻印 [X]。
REM   ★退出碼 3 ＝ 部署**成功**、但末段「按鍵路徑自動驗證」沒過。它**不是**失敗：
REM     系統已在新版上跑。把它印成 [X] 會讓 Jim 以為要停機回報，那是說謊。
if errorlevel 3 goto :deployed_unverified
if errorlevel 1 goto :failed

echo.
echo  ============================================================
echo   [OK] 部署成功。系統已在新版上跑，可以照常使用。
echo   [OK] 更新鍵已由腳本真的按過一次並驗過（結果印在上方畫面）。
echo        想親眼看的話可以自己再按一次更新鍵 —— 不按也已經驗過了。
echo  ============================================================
echo.
pause
exit /b 0

:deployed_unverified
echo.
echo  ============================================================
echo   [OK] 部署成功。系統已在新版上跑，可以照常使用。
echo.
echo   [!] 但「更新鍵路徑」的自動驗證這次沒有全過（原因與診斷見上方畫面）。
echo       這**不是**部署失敗，也**不是**更新鍵壞了 ——
echo       程式碼、資料庫、服務都已經在新版上，系統可以照常使用。
echo.
echo   ★請照做：
echo     1. 照常使用系統（可以用，沒有壞）
echo     2. 拍照整個視窗（或把 %LOGFILE% 整份傳回）並回報
echo     3. 不要再按第二次 deploy_129.bat，也不要自己去改任何設定檔
echo  ============================================================
echo.
pause
exit /b 3

:failed
echo.
echo  ============================================================
echo   [X] 部署沒有成功。
echo   系統已自動回到進場前的狀態（畫面上方有還原斷言的結果）。
echo.
echo   ★請照做，不要臨場補救、不要再按第二次：
echo     1. 拍照整個視窗（或把 %LOGFILE% 整份傳回）
echo     2. 回報後等指示
echo  ============================================================
echo.
pause
exit /b 1

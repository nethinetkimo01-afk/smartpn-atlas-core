@echo off
REM ============================================================================
REM  deploy_129.bat — ME129 雙擊包：現場唯一要執行的東西。
REM
REM  現場的動作只有一個（D-35 動作數 ＝ 1）：**對這個檔案按兩下**，然後等。
REM    看到 [OK] ＝ 好了，照常用。
REM    看到 [!] ＝ 系統可以用，但有一項收尾沒過，拍照回報。
REM    看到 [X] ＝ 停，拍照回報，**不要按第二次**（缺鑰匙那一種除外——照卡做一次再按）。
REM
REM  ★為什麼是雙擊、不是「以系統管理員身分執行」（實得 2026-07-18）：
REM    129 的提權路徑死於首命令 WinError 2；雙擊免提權才是這台唯一走得通的姿勢。
REM    備份排程也因此不帶 /rl highest（它本來就不需要提權）。
REM  ★為什麼是 cmd 不是 PowerShell（R7）：PowerShell 的 > 會把記錄檔寫成 UTF-16，
REM    129 是 cp950 的繁中 Windows，那份記錄檔貼回來會是亂碼。
REM  ★驅動 _pack_main.py／_deploy_129.py／_credcheck.py 只用標準庫（不 import flask）
REM    —— 它們必須在「還沒裝依賴」的機器上跑得起來，否則沒有資格去裝依賴。
REM ============================================================================
setlocal
cd /d "%~dp0"

set "PACKDIR=%~dp0"
set "LOGFILE=%~dp0deploy_129_last_run.log"

echo.
echo   deploy_129 — ME129 雙擊包（橋到核可版 + 每日備份 + 每晚自動更新 + 真按更新鍵）
echo   全自動。中途不會問你任何問題。請等到最後一行出現 [OK] / [!] / [X]。
echo   ★請直接按兩下本檔，不要用「以系統管理員身分執行」。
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
  echo     中止 —— 什麼都還沒動。請拍照回報。
  echo [X] 找不到 python，中止。> "%LOGFILE%"
  pause
  exit /b 2
)

REM ── 一條命令，全自動 ────────────────────────────────────────────────────────
REM ★不用 `| tee`：cmd 管線會把 errorlevel 換成管線最後一段的（tee 永遠成功）
REM   → 失敗會被讀成成功。記錄檔由 python 自己寫，退出碼直達這裡。
%BOOTPY% "%PACKDIR%_pack_main.py" --log "%LOGFILE%"

REM ── 四態分流 ────────────────────────────────────────────────────────────────
REM ★順序不可調換：cmd 的 `if errorlevel N` 語義是「**>= N**」，不是「== N」。
REM   先問 4 → 3 → 1；反過來寫的話大的會被小的先接走，訊息就全錯了。
if errorlevel 4 goto :no_cred
if errorlevel 3 goto :deployed_unverified
if errorlevel 1 goto :failed

echo.
echo  ============================================================
echo   [OK] 全部完成。系統已在最新核可版上跑，可以照常使用。
echo   [OK] 每日備份排程、每晚自動更新排程都已註冊並驗過。
echo   [OK] 更新鍵已由腳本**真的按過一次**並看著它跑完（結果在上方畫面）。
echo        以後不必再手動更新：每晚會自動更新，隔天早上就是新版。
echo  ============================================================
echo.
pause
exit /b 0

:no_cred
echo.
echo  ============================================================
echo   [X] 這台沒有鑰匙（取不到 GitHub 憑證）—— **什麼都沒有動**。
echo       請照上方那張「30 秒補法」卡做一次，然後再按兩下本檔。
echo       系統現在可以照常使用，不受影響。
echo  ============================================================
echo.
pause
exit /b 4

:deployed_unverified
echo.
echo  ============================================================
echo   [OK] 主要工作成功。系統已在最新核可版上跑，可以照常使用。
echo.
echo   [!] 但有一項收尾沒有全過（排程註冊或更新鍵驗證，原因見上方畫面）。
echo       這**不是**失敗，也**不是**系統壞了 ——
echo       程式碼、資料庫、服務都已經在新版上。
echo.
echo   ★請照做：
echo     1. 照常使用系統（可以用，沒有壞）
echo     2. 拍照整個視窗（或把 %LOGFILE% 整份傳回）並回報
echo     3. 不要再按第二次，也不要自己去改任何設定檔
echo  ============================================================
echo.
pause
exit /b 3

:failed
echo.
echo  ============================================================
echo   [X] 沒有成功。
echo   系統已自動回到進場前的狀態（畫面上方有還原斷言的結果）。
echo.
echo   ★請照做，不要臨場補救、不要再按第二次：
echo     1. 拍照整個視窗（或把 %LOGFILE% 整份傳回）
echo     2. 回報後等指示
echo  ============================================================
echo.
pause
exit /b 1

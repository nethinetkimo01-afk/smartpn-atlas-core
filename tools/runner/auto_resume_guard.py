# -*- coding: utf-8 -*-
r"""auto_resume 看門狗的**判斷**：現在該不該開一個新的 claude session？

★為什麼判斷寫在 .py 而不是寫在 .bat 裡（F-151 的教訓，2026-08-07 實得）：
  原本的 leak probe 是 .bat 內嵌的 `python -c "... %d ..."`，cmd 在**解析期**就把
  `%d'%` 吃掉，python 收到的是壞掉的字串 → SyntaxError → exit 1 →
  分支回報「leak probe 不是 0-hit」。實測 runner_log：EXPORT SKIP 39／WRITTEN 0，
  **桌面那份 STATUS 從來沒產生過，而訊息還在騙人說原因是別的**。
  ∴ 判斷邏輯一律住在版控的 .py 裡，cmd 永遠不解析它。

退出碼（.bat 只看這個，不解析文字）：
  0 = **該開**新 session
  1 = **不開**，原因印在 stdout（claude 還活著／DONE flag／額度冷卻中）
  2 = 判斷不出來（fail-closed：不開，並且要讓人看見）

★fail-closed 的方向在這裡是「**不開**」：
  誤開的代價是兩個 session 同時改同一棵工作樹 —— 2026-07-31 實得過，**互殺**。
  誤不開的代價只是慢 15 分鐘，下一次 tick 會再判一次。兩者不對稱，∴ 不確定時不開。
"""
import argparse
import glob
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SECRETS = r'D:\smartpn-secrets'
DC = r'D:\smartpn-datacenter'
DEFAULT_FLAG_GLOB = os.path.join(SECRETS, '*_DONE.flag')
DEFAULT_QUOTA_MARK = os.path.join(SECRETS, 'runner', 'QUOTA_WAIT.marker')
QUOTA_COOLDOWN_SEC = 1800          # 30 分鐘（工單：額度撞牆不連續重試）
PROC = 'claude.exe'

# ★A1-5（ORDERS_20260813_0800）登入過期。**2026-08-13 07:5x 實際撞到**：
#   新 session 一起來就是「Login expired · Please run /login」，
#   而看守只會看到「claude 不在了」⇒ 每 15 分鐘再開一個、再死一個。
#   一整夜可以開出幾十個死 session，**外面看起來一直有在動**（有 tick、有日誌），
#   實際上一件事都沒做 —— 這比整個停掉更難發現。
#   ∴ 偵測到就**停止重試**，並把唯一需要 Jim 動手的那件事寫在中樞看得到的地方。
ALERT = os.path.join(DC, '_ALERT.txt')
# 比對用的指紋一律**純 ASCII 小寫子字串**：claude CLI 的這行訊息是英文，
# 而 cp950／UTF-8 對 ASCII 的位元組相同 ⇒ 用 errors='replace' 解碼也不會漏判。
LOGIN_MARKS = ('login expired', 'please run /login', 'invalid api key',
               'authentication_error', 'oauth token has expired')
# 只看**前幾行**：登入過期是**開場**就講的。整份輸出全掃會把
# 「session 正常跑，中途引用到 'login expired' 這串字」也判成過期（本工單就含這串字，
# 而 session 會把工單讀進輸出）—— 那會讓自動化被自己的工單關掉。
LOGIN_SCAN_LINES = 3


def claude_alive():
    """回 (是否活著, 說明)。判斷不出來時**當成活著**（fail-closed → 不開）。

    ★tasklist 的輸出在繁中 Windows 是 OEM(cp950)，不是 UTF-8。
      這裡只找 `claude.exe` 這串**純 ASCII**，而 ASCII 在 cp950／cp437／UTF-8
      的位元組完全相同 ⇒ 用 errors='replace' 解碼不影響判定。
      （踩過的坑是反過來：用系統預設去讀 UTF-8 輸出會**擷取不到內容**。）
    """
    try:
        p = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq %s' % PROC, '/NH'],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=60)
    except Exception as e:
        return True, 'tasklist 跑不起來（%s）→ 保守當成活著，不開' % e
    out = p.stdout.decode('utf-8', 'replace')
    n = out.lower().count(PROC)
    return (n > 0), ('tasklist 看到 %d 個 %s' % (n, PROC))


def done_flag(pattern):
    return sorted(glob.glob(pattern))


def quota_cooling(mark, now=None):
    """回 (是否冷卻中, 還剩幾秒)。marker 不存在＝沒在冷卻。"""
    if not os.path.isfile(mark):
        return False, 0
    now = time.time() if now is None else now
    age = now - os.path.getmtime(mark)
    left = QUOTA_COOLDOWN_SEC - age
    return (left > 0), max(0, int(left))


def scan_login_expired(out_path, lines=LOGIN_SCAN_LINES):
    """回 (是否登入過期, 命中的那一行)。讀不到檔 → (False, 說明)。

    ★方向：讀不到就**當成沒過期**（不寫警報）。反過來會用「檔案沒生出來」
      造出一個假的登入警報，而假警報會讓整天停擺 —— 比漏判一輪貴得多。
      漏判的代價只是下一 tick 再判一次。
    """
    try:
        with open(out_path, 'rb') as f:
            head = f.read(8192).decode('utf-8', 'replace')
    except OSError as e:
        return False, '讀不到 %s（%s）→ 不當成過期' % (out_path, e)
    for ln in head.split('\n')[:lines]:
        low = ln.lower()
        for mk in LOGIN_MARKS:
            if mk in low:
                return True, ln.strip()[:200]
    return False, '前 %d 行沒有登入過期指紋' % lines


def write_alert(hit, path=None):
    """把「唯一需要 Jim 動手的事」寫成中樞讀得到的一個檔。★冪等，可重複寫。

    ★`path` 必須是參數而不是直接讀模組常數 `ALERT`：紅向要能把它導到臨時目錄。
      第一版寫死 `ALERT`，於是紅向「--alert 指到臨時路徑」跑出 rc=4 卻**查無檔**——
      而 rc 是對的，∴ 只驗 rc 的話這個 bug 會整條通過（實得，2026-08-13）。
    """
    path = path or ALERT
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('⛔ 登入過期，需要 Jim 執行 /login\n')
        f.write('偵測時間：%s\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
        f.write('命中的那一行：%s\n' % hit)
        f.write('\n處置：Jim 在 claude session 內執行 /login，然後**刪掉本檔**。\n')
        f.write('刪掉之後看守會自己恢復（下一 tick 就重開 session），不必再做別的。\n')
        f.write('在本檔存在期間，看守**不再開新 session** —— '
                '不然會每 15 分鐘生一個立刻死掉的 session，\n'
                '而外面只看得到「一直有在動」。\n')


def decide(flag_glob, quota_mark, now=None, alert=ALERT):
    """回 (exit_code, 原因)。★純函式（除了讀檔系統），好紅向。"""
    flags = done_flag(flag_glob)
    if flags:
        return 1, '不開：發現完成旗標 %s' % '、'.join(os.path.basename(f) for f in flags)

    # ★A1-5：登入過期期間**一律不開**。這一條要排在「claude 活著沒」之前 ——
    #   登入過期的 session 是**死的**，tasklist 看不到它，
    #   ∴ 靠 claude_alive() 永遠攔不住那串重開。
    if alert and os.path.isfile(alert):
        return 1, ('不開：⛔ 登入過期未解（%s 還在）—— 等 Jim 執行 /login 並刪掉該檔'
                   % alert)

    cooling, left = quota_cooling(quota_mark, now)
    if cooling:
        return 1, '不開：⛔ 等待額度重置，還剩 %d 秒（不連續重試）' % left

    alive, how = claude_alive()
    if alive:
        return 1, '不開：claude 還活著（%s）' % how
    return 0, '該開：沒有完成旗標、不在額度冷卻、%s' % how


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--flag-glob', default=DEFAULT_FLAG_GLOB)
    ap.add_argument('--quota-mark', default=DEFAULT_QUOTA_MARK)
    ap.add_argument('--mark-quota', action='store_true',
                    help='把「撞到額度」記下來，開始 30 分鐘冷卻')
    ap.add_argument('--clear-quota', action='store_true')
    ap.add_argument('--check-login', metavar='OUTFILE', default=None,
                    help='掃 session 輸出的前幾行；判定登入過期就寫 _ALERT.txt '
                         '並回 4（呼叫端據此停止重試）')
    ap.add_argument('--alert', default=ALERT, help='警報檔路徑（紅向可改）')
    # ★log 由 python 自己寫（UTF-8），**不讓 .bat 去 type／for-f 轉手**：
    #   .bat 是 cmd 用 OEM(cp950) 解析的，繁中經它轉手一定變亂碼。
    #   R7 的規矩是「.bat 純 ASCII，中文只走 python／prompt 檔」。
    ap.add_argument('--log', default=None)
    a = ap.parse_args(argv)

    def say(msg):
        print(msg)
        if a.log:
            try:
                d = os.path.dirname(a.log)
                if d and not os.path.isdir(d):
                    os.makedirs(d, exist_ok=True)
                with open(a.log, 'a', encoding='utf-8') as f:
                    f.write('[%s] %s\n'
                            % (time.strftime('%Y-%m-%dT%H:%M:%S'), msg))
            except OSError:
                pass

    if a.mark_quota:
        d = os.path.dirname(a.quota_mark)
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(a.quota_mark, 'w', encoding='utf-8') as f:
            f.write(time.strftime('%Y-%m-%d %H:%M:%S'))
        say('⛔ 等待額度重置：已標記冷卻 %d 秒（%s）'
            % (QUOTA_COOLDOWN_SEC, a.quota_mark))
        return 0
    if a.clear_quota:
        try:
            os.remove(a.quota_mark)
            say('已清除額度冷卻標記')
        except OSError:
            say('沒有額度冷卻標記可清')
        return 0

    if a.check_login:
        expired, hit = scan_login_expired(a.check_login)
        if expired:
            try:
                write_alert(hit, a.alert)
            except OSError as e:
                say('⛔ 登入過期，但警報檔寫不出來（%s）—— 仍回 4 要求停止重試' % e)
                return 4
            say('⛔ 偵測到登入過期 → 已寫 %s，停止重試。命中：%s' % (a.alert, hit))
            return 4
        say('登入正常（%s）' % hit)
        return 0

    try:
        rc, why = decide(a.flag_glob, a.quota_mark, alert=a.alert)
    except Exception as e:
        say('判斷失敗（%s）→ fail-closed 不開' % e)
        return 2
    say(why)
    return rc


if __name__ == '__main__':
    sys.exit(main())

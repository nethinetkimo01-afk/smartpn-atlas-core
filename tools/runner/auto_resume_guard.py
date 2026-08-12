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
DEFAULT_FLAG_GLOB = os.path.join(SECRETS, '*_DONE.flag')
DEFAULT_QUOTA_MARK = os.path.join(SECRETS, 'runner', 'QUOTA_WAIT.marker')
QUOTA_COOLDOWN_SEC = 1800          # 30 分鐘（工單：額度撞牆不連續重試）
PROC = 'claude.exe'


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


def decide(flag_glob, quota_mark, now=None):
    """回 (exit_code, 原因)。★純函式，好紅向。"""
    flags = done_flag(flag_glob)
    if flags:
        return 1, '不開：發現完成旗標 %s' % '、'.join(os.path.basename(f) for f in flags)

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

    try:
        rc, why = decide(a.flag_glob, a.quota_mark)
    except Exception as e:
        say('判斷失敗（%s）→ fail-closed 不開' % e)
        return 2
    say(why)
    return rc


if __name__ == '__main__':
    sys.exit(main())

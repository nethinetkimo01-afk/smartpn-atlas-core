# -*- coding: utf-8 -*-
r"""A0：auto_resume 常駐看門狗（ORDERS_20260813_0900）。

迴圈（就是工單寫的那個）：
    每 15 分鐘一次：
      claude 還活著            → 什麼都不做
      ALL_DONE.flag 在         → 結束
      _ALERT.txt 在（登入過期）→ 不開，等 Jim /login 後刪檔
      否則                     → cd D:\smartpn-mp-model-wt，開新 session，
                                 送【固定開場句】
不用排程、不用 /rp 存密碼。

★★為什麼這支是 .py 而不是 .bat —— **2026-08-13 當場實得，不是預防**：
  第一版照工單寫成 `_auto\resume.bat`。`@echo on` 逐行追出來的實跡是：
      call :log "RESUME LOOP start ..."
      pushd "D:\smartpn-mp-model-wt"
      type ... | claude -p ...
  中間的 `set /a TICK=0`、`:LOOP`、`ALL_DONE.flag` 檢查、`_ALERT.txt` 檢查、
  **以及 `tasklist | findstr claude.exe` 那道防重開的檢查，全部沒有執行**，
  而且**沒有任何錯誤訊息**。結果是 claude 明明活著它照樣開了第二個 session ——
  正是 2026-07-31 量到會**互殺**的那個形狀。
  它壞的方式是安靜的：日誌有行、rc=0、外面看起來一切正常。
  這與 `auto_resume_guard.py` 檔頭記的 F-151 是同一種病（cmd 在解析期就把邏輯吃掉），
  該檔的結論早就寫著「判斷邏輯一律住在版控的 .py 裡，cmd 永遠不解析它」——
  本輪只是再證一次，並且**照那條結論做完**。
  `_auto\resume.bat` 因此降成兩行啟動器：cmd 只負責叫 python，不做任何判斷。

★fail-closed 的方向：判斷不出來時**不開**。
  誤開 ＝ 兩個 session 改同一棵工作樹（互殺，實得）；誤不開 ＝ 慢 15 分鐘。
  兩者不對稱，∴ 不確定時不開。
"""
import argparse
import os
import re
import subprocess
import sys
import time
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
DC = r'D:\smartpn-datacenter'
WORK = r'D:\smartpn-mp-model-wt'
PROMPT = os.path.join(DC, '_auto', 'resume_prompt.txt')
FLAG = os.path.join(DC, 'ALL_DONE.flag')
ALERT = os.path.join(DC, '_ALERT.txt')
LOG = os.path.join(DC, '_resume.log')
STATUS = os.path.join(DC, 'STATUS.md')
PROC = 'claude.exe'

# ★A0-3（中樞 2026-08-13 追加）：**進程活著 ≠ 有在做事**。
#   今天實際死鎖的形狀就是這個：claude.exe 活著 ⇒ 判「不開」；
#   而那個活著的 session 正卡在等人裁決，一個字都沒在動。
#   兩個「不開」的理由各自都對，合起來就是**整天不動，而且看起來很健康**。
#   ∴ 判準加上第二個維度：**心跳有沒有在跳**。
#   心跳來源＝資料中心 `STATUS.md` 的 `心跳:` 那一行（每完成一項就重寫）。
IDLE_SEC = 20 * 60
_HB_RE = re.compile(r'^心跳:\s*(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})\s*([+-]\d{4})?')

sys.path.insert(0, HERE)
import auto_resume_guard as G          # noqa: E402（登入過期偵測共用同一支，R25）
import state_machine as SM             # noqa: E402（判斷的單一真相源，C-033）


def log(msg, path=LOG):
    stamp = datetime.now().astimezone().strftime('%Y-%m-%dT%H:%M:%S%z')
    line = '[%s] %s' % (stamp, msg)
    print(line)
    try:
        d = os.path.dirname(path)
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(path, 'a', encoding='utf-8', newline='\n') as f:
            f.write(line + '\n')
    except OSError:
        pass                       # 寫不了日誌不該讓看門狗整個掛掉


def claude_alive():
    """回 (是否活著, 說明)。★判斷不出來時**當成活著** → 不開（見檔頭 fail-closed）。

    tasklist 在繁中 Windows 輸出 cp950，但我們只找 `claude.exe` 這串**純 ASCII**，
    而 ASCII 在 cp950／UTF-8 的位元組相同 ⇒ errors='replace' 不影響判定。
    """
    try:
        p = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq %s' % PROC, '/NH'],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=60)
    except Exception as e:
        return True, 'tasklist 跑不起來（%s）→ 保守當成活著，不開' % e
    out = p.stdout.decode('utf-8', 'replace')
    n = out.lower().count(PROC)
    return n > 0, 'tasklist 看到 %d 個 %s' % (n, PROC)


def heartbeat_age(status=STATUS, now=None):
    """回 (幾秒沒動, 說明)。讀不到／看不懂 → (None, 原因)。

    ★讀不到時回 None 而不是回一個很大的數字：`None` 會被 `decide()` 當成
      「問不出來」⇒ 不判閒置（保守）。回大數字則會讓「STATUS 檔不見了」
      長得跟「真的閒置很久」一模一樣，然後每 15 分鐘開一個 session 進去。
    """
    try:
        with open(status, encoding='utf-8', errors='replace') as f:
            head = f.read(4096)
    except OSError as e:
        return None, '讀不到 %s（%s）' % (status, e)
    for ln in head.split('\n'):
        m = _HB_RE.match(ln.strip())
        if not m:
            continue
        stamp = m.group(1).replace('T', ' ')
        tz = m.group(2)
        try:
            dt = datetime.strptime(stamp + (tz or ''),
                                   '%Y-%m-%d %H:%M:%S' + ('%z' if tz else ''))
        except ValueError as e:
            return None, '心跳時間看不懂（%s）：%s' % (e, ln.strip()[:60])
        now = now or datetime.now().astimezone()
        if dt.tzinfo is None:            # 沒帶時區就當本機時區，別讓它變 UTC
            dt = dt.replace(tzinfo=now.tzinfo)
        return (now - dt).total_seconds(), '心跳 %s' % dt.strftime('%H:%M:%S')
    return None, 'STATUS 裡找不到「心跳:」那一行'


def decide(flag=FLAG, alert=ALERT, status=STATUS, idle_sec=IDLE_SEC, now=None):
    """回 ('stop'|'skip'|'launch', 原因)。

    ★★B2／C-033（2026-08-13）：本函式**只負責量五個維度**，判斷整個交給
      `state_machine.decide_resume_loop()` —— 那支是純函式，已被 84 種組合走過
      （`test_state_machine.py`：84/84、自檢六項全綠、六項紅向都轉紅過）。
      量測與判斷分家的理由：判斷混在 I/O 裡就只能等真的發生才驗得到，
      而先前的自動化正是這樣「撞到一個補一個」（Jim 原話：造一台車先給消費者開）。

    ★這一版**改掉了兩處**與規格書 18 部 11-2 決策表不符的舊行為：
      ① 心跳讀不到（全新環境沒有 STATUS）舊版回 skip「保守不判閒置」。
         照決策表那是**閒置**（自檢⑤）—— 舊行為會讓第一次上路永遠等不到心跳，
         看起來像很健康地什麼都不做。
      ② 沒有 claude ＋ 有警報，舊版一律不開。決策表相同（R_HOLD），這一條沒變；
         但**有 session ＋ 閒置**時警報不擋（自檢③），舊版在上一輪已修，這裡沿用。
    """
    if os.path.isfile(flag):
        return 'stop', '收工：發現 %s' % flag

    # ── 量五個維度（這裡只做 I/O，不做判斷）──────────────────────────
    alive, how = claude_alive()
    s = SM.S_ALIVE if alive else SM.S_NONE
    age, hb = heartbeat_age(status, now)
    if age is None:
        h = SM.H_NOSTATUS
    elif age > idle_sec:
        h = SM.H_STALE
    else:
        h = SM.H_FRESH
    a = SM.A_LOGIN if os.path.isfile(alert) else SM.A_NONE
    # ★鎖與工單這兩個維度**在看門狗這一側不影響決策**（決策表 11-2 沒有用到它們）：
    #   鎖是 session 之間分工用的；「無新工單也要開」是 11-2 已經寫死的行為。
    #   ∴ 這裡餵中性值，不去多做兩次 I/O 假裝有在看。
    l, o = SM.L_NONE, SM.O_NEW

    what = SM.decide_resume_loop(s, h, l, a, o)
    detail = '%s／%s／%s' % (how, hb, '有警報' if a == SM.A_LOGIN else '無警報')
    if what == SM.R_LAUNCH:
        return 'launch', '該開（無 session）：%s' % detail
    if what == SM.R_PROMPT:
        return 'launch', ('★該開（閒置）：%s —— 進程活著不等於有在做事'
                          '（門檻 %d 分）' % (detail, idle_sec // 60))
    if what == SM.R_HOLD:
        return 'skip', ('不開：⛔ 登入過期未解（%s 還在）—— 等 Jim 執行 /login 並刪掉該檔'
                        % alert)
    return 'skip', '不開：claude 還活著且心跳新鮮（%s，門檻 %d 分）' % (
        detail, idle_sec // 60)


def kill_idle_sessions():
    """把閒置的 claude 進程結束掉。回 (結束幾個, 說明)。

    ★C-036：**不要對既有 session 模擬鍵盤**。實得（2026-08-13）：
      開場句被「打」進輸入框卻**送不出去**，Jim 手按 Enter 也無效，
      自己重打一次同樣的句子才送得出去 —— 模擬鍵盤在終端機上不可靠。
      ∴ 改成「結束它，再用參數方式開一個新的」。
      **閒置 >20 分的 session 本來就沒在做事，結束不損失**（工單原話）。
    """
    try:
        p = subprocess.run(['taskkill', '/F', '/IM', PROC],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=120)
    except Exception as e:
        return 0, 'taskkill 跑不起來（%s）' % e
    out = p.stdout.decode('utf-8', 'replace') + p.stdout.decode('cp950', 'replace')
    n = out.upper().count('SUCCESS') + out.count('成功')
    return n, 'taskkill %s rc=%d（結束 %d 個）' % (PROC, p.returncode, n)


def launch(prompt, work, claude, model, out):
    """開一個新 session，把固定開場句**當參數帶進去**。回 (rc, 輸出檔路徑)。

    ★★C-036 的修法就在這一行的形狀上：
        claude --dangerously-skip-permissions "<開場句>"
      指令**作為 argv 傳進去**，不經 stdin、不模擬鍵盤、不需要有人按 Enter。

    ★開場句是繁體中文，而 `.bat`／cmd 會以 OEM(cp950) 解析命令列 ——
      所以這一步**必須留在 python 裡**：`subprocess` 傳的是 list（不經 shell），
      Windows 端由 python 以 UTF-16 呼叫 CreateProcess，中文原樣送達。
      （同一串字若寫進 .bat 的命令列，會在**解析期**就變成亂碼 —— R7。）
    """
    text = open(prompt, encoding='utf-8', errors='replace').read().strip()
    with open(out, 'wb') as fout:
        p = subprocess.run([claude, '--model', model,
                            '--dangerously-skip-permissions', '-p', text],
                           cwd=work, stdin=subprocess.DEVNULL, stdout=fout,
                           stderr=subprocess.STDOUT)
    return p.returncode, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--interval', type=int, default=900, help='秒；預設 15 分鐘')
    ap.add_argument('--max-ticks', type=int, default=0, help='0＝永遠；>0 給自檢用')
    ap.add_argument('--prompt', default=PROMPT)
    ap.add_argument('--work', default=WORK)
    ap.add_argument('--flag', default=FLAG)
    ap.add_argument('--alert', default=ALERT)
    ap.add_argument('--status', default=STATUS, help='心跳來源（A0-3）')
    ap.add_argument('--idle-sec', type=int, default=IDLE_SEC,
                    help='心跳超過幾秒沒動就判閒置（A0-3，預設 1200＝20 分）')
    ap.add_argument('--log', default=LOG)
    ap.add_argument('--claude', default='claude')
    ap.add_argument('--model', default='opus')
    ap.add_argument('--out', default=os.path.join(
        os.environ.get('TEMP', '.'), 'smartpn_resume_out.txt'))
    ap.add_argument('--dry-run', action='store_true',
                    help='只判斷、不真的開 session（自檢用）')
    a = ap.parse_args(argv)

    for p, what in ((a.prompt, '開場句'), (a.work, '工作區')):
        if not os.path.exists(p):
            log('FATAL 找不到%s：%s' % (what, p), a.log)
            return 3

    log('RESUME LOOP 啟動  interval=%ds  work=%s  max_ticks=%s'
        % (a.interval, a.work, a.max_ticks or '∞'), a.log)

    tick = 0
    while True:
        tick += 1
        what, why = decide(a.flag, a.alert, a.status, a.idle_sec)
        log('TICK %d %s' % (tick, why), a.log)

        if what == 'stop':
            return 0
        if what == 'launch':
            if a.dry_run:
                log('TICK %d [dry-run] 這裡會開新 session（未開）' % tick, a.log)
            else:
                # ★C-036：判成「閒置」時，先**結束**那個沒在做事的 session，
                #   再用參數方式開一個新的 —— 不對它模擬鍵盤（送不出去，實得）。
                if '閒置' in why:
                    n, khow = kill_idle_sessions()
                    log('TICK %d 閒置 → 先結束既有 session：%s' % (tick, khow), a.log)
                rc, out = launch(a.prompt, a.work, a.claude, a.model, a.out)
                log('TICK %d session 結束 rc=%d' % (tick, rc), a.log)
                expired, hit = G.scan_login_expired(out)
                if expired:
                    G.write_alert(hit, a.alert)
                    log('TICK %d ⛔ 登入過期 → 已寫 %s，停止重開'
                        % (tick, a.alert), a.log)

        if a.max_ticks and tick >= a.max_ticks:
            log('LOOP 停止：達到 max_ticks=%d' % a.max_ticks, a.log)
            return 0
        time.sleep(a.interval)


if __name__ == '__main__':
    sys.exit(main())

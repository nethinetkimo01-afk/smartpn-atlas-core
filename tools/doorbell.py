# -*- coding: utf-8 -*-
"""門鈴與心跳(往來 012 第一項)。

由排程 SMARTPN_DOORBELL 每 30 分鐘叫一次(`pythonw tools\\doorbell.py`)。每一輪:

1. 拿輪鎖(Windows 檔案鎖,行程結束 OS 自動放 → 不會有死鎖殘檔)。
   拿不到 = 上一輪(或互動 session 的 --hold)還在跑 → 只在心跳帳記一行「疊跑」就結束,
   **不碰 00_心跳.md**(012 驗收 3)。
2. 掃往來資料夾:有 NNN_中樞_ 沒有 NNN_執行端_回報_ 的編號。
3. 寫 00_心跳.md(開工)→ 有編號:派一個 claude -p 照協定執行;
   沒有編號:看 00_任務順序.md「現在的位置」表的「在等誰」欄,有「執行端」= 佇列有事,派工;
   沒有 = 佇列空。
4. 寫 00_心跳.md(收工 / 佇列空)。歷程每次都 append 進 3_過程\\心跳帳.md。

00_心跳.md 是唯一准原地覆寫的產出檔(012 第一項 B)。

另兩個入口:
  --hold <誰>        互動 session 開工時在背景跑,持輪鎖到被停為止(避免排程與互動 session 同樹互殺)
  --beat <狀態> <在做> [<上一輪結果>]   持鎖者(互動 session)自己寫心跳

測試用環境變數:DOORBELL_DC、DOORBELL_LOCKDIR、DOORBELL_DISPATCH(claude / none)、DOORBELL_NOW。
"""
import datetime
import json
import msvcrt
import os
import re
import subprocess
import sys
import time

DC = os.environ.get('DOORBELL_DC', r'D:\smartpn-datacenter\DC')
LOCKDIR = os.environ.get('DOORBELL_LOCKDIR', r'D:\smartpn-secrets\doorbell')



def _dispatch_mode():
    """環境變數優先;否則讀 LOCKDIR\\dispatch.txt(claude / none);都沒有 = claude。排程的動作不帶環境變數,靠這個檔切。"""
    if os.environ.get('DOORBELL_DISPATCH'):
        return os.environ['DOORBELL_DISPATCH']
    try:
        return open(os.path.join(LOCKDIR, 'dispatch.txt'), encoding='utf-8').read().strip() or 'claude'
    except OSError:
        return 'claude'


DISPATCH = _dispatch_mode()
WORK = r'D:\smartpn-mp-model-wt'
CLAUDE = r'C:\Users\jim\AppData\Roaming\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe'
ROUND_TIMEOUT = 6 * 3600          # 一輪最長 6 小時;超過算不過(下一輪會因鎖已放而接手)

CHANNEL_REL = r'2_指令\00_中樞與執行端往來'
HEART_REL = '00_心跳.md'
HEART_LOG_REL = r'3_過程\心跳帳.md'
QUEUE_REL = '00_任務順序.md'


def p(rel):
    return os.path.join(DC, rel)


def now():
    if os.environ.get('DOORBELL_NOW'):
        return os.environ['DOORBELL_NOW']
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


# ---------- 掃描 ----------

def unreplied(channel=None):
    """有 NNN_中樞_*.md、沒有 NNN_執行端_回報_*.md 的編號,小到大。"""
    names = os.listdir(channel or p(CHANNEL_REL))
    hub = {n[:3] for n in names if re.match(r'^\d{3}_中樞_.*\.md$', n)}
    rep = {n[:3] for n in names if re.match(r'^\d{3}_執行端_回報_.*\.md$', n)}
    return sorted(hub - rep)


def queue_waiting_on_executor(text):
    """00_任務順序.md「現在的位置」表裡,「在等誰」欄有「執行端」的線。表找不到 → None(不當成佇列空)。"""
    m = re.search(r'^## 現在的位置\s*$(.*?)(?=^## |\Z)', text, re.M | re.S)
    if not m:
        return None
    rows = [r for r in m.group(1).split('\n') if r.startswith('|')]
    if len(rows) < 2:
        return None
    head = [c.strip() for c in rows[0].strip('|').split('|')]
    if '在等誰' not in head:
        return None
    k = head.index('在等誰')
    out = []
    for r in rows[2:]:
        cells = [c.strip() for c in r.strip('|').split('|')]
        if len(cells) > k and '執行端' in cells[k]:
            out.append(cells[0].replace('*', ''))
    return out


# ---------- 心跳 ----------

def beat(state, doing, last):
    t = now()
    body = '時間:%s\n狀態:%s\n現在在做:%s\n上一輪結果:%s\n' % (t, state, doing, last)
    open(p(HEART_REL), 'w', encoding='utf-8', newline='\n').write(body)        # 唯一例外:原地覆寫
    log_line('| %s | %s | %s | %s |' % (t, state, doing, last))


def log_line(line):
    f = p(HEART_LOG_REL)
    if not os.path.exists(f):
        open(f, 'w', encoding='utf-8', newline='\n').write(
            '# 心跳帳(歷程,只 append)\n\n> 現況看 `DC\\00_心跳.md`;本檔是它每一次寫入的歷程(往來 012 第一項 B)。\n\n'
            '| 時間 | 狀態 | 現在在做 | 上一輪結果 |\n|---|---|---|---|\n')
    open(f, 'a', encoding='utf-8', newline='\n').write(line.replace('\n', ' ') + '\n')


def last_result():
    try:
        return open(os.path.join(LOCKDIR, 'last_result.txt'), encoding='utf-8').read().strip() or '無紀錄'
    except OSError:
        return '無紀錄(第一輪)'


def save_result(r):
    open(os.path.join(LOCKDIR, 'last_result.txt'), 'w', encoding='utf-8', newline='\n').write(r + '\n')


# ---------- 鎖 ----------

def take_lock():
    """拿到 → 回傳開著的檔案(行程活著就一直持有);拿不到 → None。"""
    os.makedirs(LOCKDIR, exist_ok=True)
    fh = open(os.path.join(LOCKDIR, 'round.lock'), 'a+b')
    try:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        fh.close()
        return None
    return fh


def set_holder(who):
    open(os.path.join(LOCKDIR, 'holder.txt'), 'w', encoding='utf-8', newline='\n').write(
        '%s / pid %d / %s\n' % (who.replace('|', '/'), os.getpid(), now()))   # 會被抄進心跳帳表格,不得含 |


def holder():
    try:
        return open(os.path.join(LOCKDIR, 'holder.txt'), encoding='utf-8').read().strip()
    except OSError:
        return '不明'


# ---------- 派工 ----------

PROMPT = (
    '你是執行端,這一輪是門鈴(排程 SMARTPN_DOORBELL)叫醒的,沒有人在旁邊。\n'
    '本輪的資料中心(以下簡稱 DC)= %(dc)s。\n'
    '先讀 %(dc)s\\2_指令\\00_中樞與執行端往來\\_協定.md,再讀 %(dc)s\\00_中樞必讀.md、%(dc)s\\00_現在狀態.md(沒有就略過)。\n'
    '%(task)s\n'
    '照協定執行:只執行往來資料夾裡的指令檔;每一項動手前先跑 python tools\\order_gate.py check <NNN> "<那一項標題片段>",'
    'exit 不是 0 就不執行那一項(寫進待中樞裁,跳下一項);每子項三件齊才開下一項;'
    '每則跑完寫 NNN_執行端_回報_日期.md。順序以最新一則中樞工單對順序的裁定為準,沒有裁定就編號小到大。'
    '只有三種情況停手(真紅 / 要 Jim 裁 / 要中樞裁),其餘不停。對人輸出一律繁體中文。'
    '禁止用 heredoc 寫任何檔(用 Write 寫 .py 再跑)。紅線照 00_中樞必讀.md 與各工單。'
    '每開始一則、做完一則,跑 python tools\\doorbell.py --beat 開工 "<哪一則第幾項>" 更新心跳。'
)


def dispatch(task_line, logname):
    if DISPATCH != 'claude':
        return '過', '只掃描未派工(DOORBELL_DISPATCH=%s)' % DISPATCH
    os.makedirs(os.path.join(LOCKDIR, 'logs'), exist_ok=True)
    lp = os.path.join(LOCKDIR, 'logs', logname)
    env = dict(os.environ, DOORBELL_CHILD='1',
               ATLAS_LEAK_VOCAB=r'D:\smartpn-secrets\leak_vocab.txt',
               ATLAS_RECON_DIR=r'D:\smartpn-secrets\real_db_for_recon')
    with open(lp, 'w', encoding='utf-8', errors='replace') as out:
        try:
            r = subprocess.run([CLAUDE, '-p', PROMPT % {'dc': DC, 'task': task_line},
                                '--permission-mode', 'bypassPermissions'],
                               cwd=WORK, stdout=out, stderr=subprocess.STDOUT, env=env,
                               timeout=ROUND_TIMEOUT, creationflags=0x08000000)   # CREATE_NO_WINDOW
        except subprocess.TimeoutExpired:
            return '不過', '派工超過 %d 小時被停(log %s)' % (ROUND_TIMEOUT // 3600, logname)
        except OSError as e:
            return '不過', '派工起不來:%s' % e
    return ('過' if r.returncode == 0 else '不過'), 'claude 結束 exit %d(log %s)' % (r.returncode, logname)


# ---------- 入口 ----------

def round_():
    fh = take_lock()
    if fh is None:
        log_line('| %s | 疊跑 | 持鎖者:%s | 本輪直接結束,00_心跳.md 未動;唯讀掃到未回報:%s |'
                 % (now(), holder(), '、'.join(unreplied()) or '無'))
        return 0
    set_holder('排程輪')
    prev = last_result()
    nums = unreplied()
    stamp = now().replace(':', '').replace('-', '')[:15]
    if nums:
        doing = '往來 %s(未回報,照協定執行)' % '、'.join(nums)
        beat('開工', doing, prev)
        ok, why = dispatch('本輪找到未回報的中樞編號:%s。' % '、'.join(nums), 'round_%s.log' % stamp)
        res = '%s:%s' % (ok, why)
        beat('收工', '無', res)
    else:
        try:
            q = queue_waiting_on_executor(open(p(QUEUE_REL), encoding='utf-8').read())
        except OSError:
            q = None
        if q is None:
            beat('開工', '讀 00_任務順序.md', prev)
            res = '不過:00_任務順序.md 讀不到「現在的位置 / 在等誰」,無法判斷佇列'
            beat('收工', '無', res)
        elif q:
            doing = '佇列:%s(在等執行端)' % '、'.join(q)
            beat('開工', doing, prev)
            ok, why = dispatch('往來資料夾沒有未回報的編號。接 DC\\00_任務順序.md 的佇列,'
                               '做「在等誰」= 執行端 的線:%s。' % '、'.join(q), 'round_%s.log' % stamp)
            res = '%s:%s' % (ok, why)
            beat('收工', '無', res)
        else:
            res = '過:沒有未回報編號,佇列裡沒有在等執行端的線'
            beat('佇列空', '無', prev)
    save_result(res)
    fh.close()
    return 0


def hold(who):
    fh = take_lock()
    if fh is None:
        print('拿不到輪鎖:%s' % holder(), flush=True)
        return 1
    set_holder(who)
    log_line('| %s | 互動持鎖 | %s | 排程輪在此期間會疊跑結束 |' % (now(), who))
    print('持鎖:%s(停掉本行程即放鎖)' % who, flush=True)
    while True:
        time.sleep(60)


def main(argv):
    if sys.stdout is not None:                    # pythonw(排程)沒有 stdout
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if len(argv) >= 2 and argv[0] == '--hold':
        return hold(argv[1])
    if len(argv) >= 3 and argv[0] == '--beat':
        last = argv[3] if len(argv) >= 4 else last_result()
        beat(argv[1], argv[2], last)
        return 0
    if argv and argv[0] == '--scan':
        print(unreplied())
        return 0
    return round_()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

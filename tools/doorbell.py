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
   往來 027 第一項(再取代 023 第二項版):改看「下一件事誰做」—— 「在等誰」字首是 Jim / 中樞 才跳過,
   其餘(執行端、不等任何人)都算可做;字首不在封閉清單(Jim / 中樞 / 執行端 / 不等任何人)⇒ 擋下回報,不猜。
   往來 028 第一項(補 027):封閉清單加第五種 暫停;派工跳過字首 Jim / 中樞 / 暫停 三種。
   往來 023 第二項(取代 _協定.md 五 A 第 3 條):「還剩幾步」= 0 的線不算;照表由上而下取第一條派工;
   連續兩輪佇列空 ⇒ 第三輪開場重讀往來資料夾與佇列各一次,仍空才寫佇列空,心跳帳記「已複查」。
4. 寫 00_心跳.md(收工 / 佇列空)。歷程每次都 append 進 3_過程\\心跳帳.md。

00_心跳.md 是唯一准原地覆寫的產出檔(012 第一項 B)。

往來 017(心跳分不出死活):
- 第一項 派工期間本輪行程每 BEAT_SEC(預設 2 分)寫一次週期心跳 —— 只在派出去的 claude 還活著時寫,
  只更新「時間」與「現在在做」,狀態維持「開工」。
- 第二項 拿到輪鎖後、掃編號之前先判上一輪:心跳狀態「開工」且超過 DEAD_SEC(預設 5 分)沒動 = 上一輪無聲死亡,
  心跳帳記一行;本輪照常接手,派工指示寫明死在哪一項、那一項從頭重做。
- 第三項 派工時寫 CURRENT(D:\\smartpn-station\\doorbell_current.json,不進 DC / repo):pid、現在在做、起始時間;
  派出去的 claude 每次 --beat 更新項目與起始時間;週期心跳順手記可用記憶體;claude 正常結束(exit 0)才刪。
  claude 異常結束(被砍 / exit 非 0)→ 不寫收工、不刪 CURRENT,留給下一輪判死並寫進心跳帳。

往來 055 第二項(門鈴看門狗):排程輪開場拿不到輪鎖、持鎖者是「排程輪」且已持鎖超過 STUCK_SEC(預設 180 分)
⇒ 心跳帳記「上一輪逾時收掉」一行、換一把新鎖(round_epoch.txt 加 1,鎖檔改 round.<N>.lock)、本輪照常開工。
不殺任何行程(Windows 檔案鎖別的行程放不掉,所以換鎖不是解鎖;舊行程自己結束或留著都不管)。
互動持鎖(--hold)不收。收掉過 ⇒ 心跳「現在在做」尾巴加「(上一輪逾時收掉,見心跳帳 HH:MM)」,
直到下一輪正常收工(finish)才拿掉。

另兩個入口:
  --hold <誰>        互動 session 開工時在背景跑,持輪鎖到被停為止(避免排程與互動 session 同樹互殺);
                     持鎖期間心跳是「開工」⇒ 每 BEAT_SEC 刷新時間(往來 057 第 39 筆)
  --beat <狀態> <在做> [<上一輪結果>]   持鎖者(互動 session / 派出去的 claude)自己寫心跳

測試用環境變數:DOORBELL_DC、DOORBELL_LOCKDIR、DOORBELL_DISPATCH(claude / none)、DOORBELL_NOW、
DOORBELL_CLAUDE(.py = 用本 python 跑的假 claude)、DOORBELL_CURRENT、DOORBELL_BEAT_SEC、DOORBELL_DEAD_SEC、
DOORBELL_STUCK_SEC。
"""
import ctypes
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
CLAUDE = os.environ.get('DOORBELL_CLAUDE',
                        r'C:\Users\jim\AppData\Roaming\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe')
ROUND_TIMEOUT = 6 * 3600          # 一輪最長 6 小時;超過算不過(下一輪會因鎖已放而接手)
CURRENT = os.environ.get('DOORBELL_CURRENT', r'D:\smartpn-station\doorbell_current.json')   # 017 第三項:不進 DC、不進 repo
BEAT_SEC = int(os.environ.get('DOORBELL_BEAT_SEC') or 120)    # 017 第一項:中樞定的預設值,不是門檻
DEAD_SEC = int(os.environ.get('DOORBELL_DEAD_SEC') or 300)    # 017 第一項:同上
STUCK_SEC = int(os.environ.get('DOORBELL_STUCK_SEC') or 180 * 60)   # 往來 055 第二項:逾時門檻,不是判準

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


def remaining(cell):
    """「還剩幾步」格 → 第一個整數;沒有數字 → None(讀不出來不當成 0,不得因此寫佇列空)。"""
    m = re.search(r'\d[\d,]*', cell.replace('*', ''))
    return int(m.group(0).replace(',', '')) if m else None


WHO = ('Jim', '中樞', '執行端', '不等任何人', '暫停')   # 往來 027 第一項 + 028 第一項(加 暫停):「在等誰」欄封閉清單,不得自行擴充
WHO_SKIP = ('Jim', '中樞', '暫停')   # 028 第一項:暫停 = 這條線現在不准動,不論剩幾步;執行端不得自行解除


def who_head(cell):
    """「在等誰」格 → 字首那一個詞(去 ** 與空白;括號說明不看);不在封閉清單 → None(不得猜)。"""
    s = cell.replace('*', '').strip()
    for w in WHO:
        if s.startswith(w):
            return w
    return None


def queue_waiting_on_executor(text):
    """00_任務順序.md「現在的位置」表裡,執行端可做、且還有剩餘步數的線,照表由上而下。
    往來 027 第一項(取代 _協定.md 五 A 第 3 條 C-1559 版):看【下一件事誰做】不看【在等誰】——
    「在等誰」字首是 Jim / 中樞 / 暫停(028 第一項)才跳過,其餘(執行端、不等任何人)一律算執行端可做。
    往來 023 第二項(沿用):「還剩幾步」= 0 的線不算;讀不出數字的照算(不當成 0)。
    表找不到 → None(不當成佇列空)。
    「在等誰」字首不在封閉清單(027 RD-3)→ 回 ('BAD', [線〈字面〉, ...]):整輪擋下回報,不派、不寫佇列空。"""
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
    j = head.index('還剩幾步') if '還剩幾步' in head else None
    # 往來 043 第一項:表第一欄「急」(1~9 整數,1 最急)。先取可做的線(028 判準不變),再照「急」由小到大、同急照表由上而下。
    # 「急」空白 / 非整數 / 超出 1~9 ⇒ 擋下回報、不派(照 028 對封閉清單的做法)。只驗【可做的線】——
    # 043 第一項乾跑表裡 跳過 / 不算 的列(治理、C 129、補 ×3)沒給急數。表沒有「急」欄 ⇒ 照 028 舊判法(由上而下)。
    u = head.index('急') if '急' in head else None
    line = head.index('線') if '線' in head else 0
    out, bad = [], []
    for n, r in enumerate(rows[2:]):
        cells = [c.strip() for c in r.strip('|').split('|')]
        if len(cells) <= k:
            continue
        name = cells[line].replace('*', '') if len(cells) > line else ''
        w = who_head(cells[k])
        if w is None:
            bad.append('%s〈%s〉' % (name, cells[k]))
            continue
        if w not in WHO_SKIP:
            if j is not None and len(cells) > j and remaining(cells[j]) == 0:
                continue
            if u is not None:
                uc = cells[u].replace('*', '').strip() if len(cells) > u else ''
                if not URG_RE.match(uc):
                    bad.append('%s〈急:%s〉' % (name, uc or '空白'))
                    continue
                out.append((int(uc), n, name))
            else:
                out.append((0, n, name))
    if bad:
        return ('BAD', bad)
    return [x[2] for x in sorted(out)]


URG_RE = re.compile(r'^[1-9]$')      # 往來 043 第一項:「急」只准 1~9 的整數


HERE = os.path.dirname(os.path.abspath(__file__))


def simple_selfcheck():
    """佇列空的輪:跑 preflight --items 3,5,12(往來 035 第四項第 1 點),回一行結果;跑不起來照實回,不當成過。"""
    try:
        pf = os.environ.get('DOORBELL_PREFLIGHT') or os.path.join(HERE, 'preflight.py')     # 測試把本檔拷到暫存夾跑時指回真的那一支
        r = subprocess.run([sys.executable, pf, '--dc', DC, '--items', '3,5,12'],
                           capture_output=True, encoding='utf-8', errors='replace', timeout=300,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        out = (r.stdout or '').strip().splitlines()
        err = (r.stderr or '').strip().splitlines()
        return (out[-1] if out else 'preflight 簡化沒有輸出(rc=%d;%s)' % (r.returncode, err[-1] if err else '無錯誤訊息')).replace('|', '/')[:600]
    except Exception as e:
        return 'preflight 簡化跑不起來:%s' % type(e).__name__


def empty_streak():
    try:
        return int(open(os.path.join(LOCKDIR, 'empty_streak.txt'), encoding='utf-8').read().strip() or 0)
    except (OSError, ValueError):
        return 0


def save_empty_streak(n):
    open(os.path.join(LOCKDIR, 'empty_streak.txt'), 'w', encoding='utf-8', newline='\n').write('%d\n' % n)


def read_queue():
    try:
        return queue_waiting_on_executor(open(p(QUEUE_REL), encoding='utf-8').read())
    except OSError:
        return None


# ---------- 心跳 ----------

def beat(state, doing, last):
    t = now()
    doing = doing + note_suffix(doing)                # 往來 055 第二項第 2 點

    body = '時間:%s\n狀態:%s\n現在在做:%s\n上一輪結果:%s\n' % (t, state, doing, last) + progress_lines(doing)   # 035 第二項第 1 點
    open(p(HEART_REL), 'w', encoding='utf-8', newline='\n').write(body)        # 唯一例外:原地覆寫
    log_line('| %s | %s | %s | %s |' % (t, state, doing, last))


def log_line(line):
    f = p(HEART_LOG_REL)
    if not os.path.exists(f):
        open(f, 'w', encoding='utf-8', newline='\n').write(
            '# 心跳帳(歷程,只 append)\n\n> 現況看 `DC\\00_心跳.md`;本檔是它每一次寫入的歷程(往來 012 第一項 B)。\n\n'
            '| 時間 | 狀態 | 現在在做 | 上一輪結果 |\n|---|---|---|---|\n')
    open(f, 'a', encoding='utf-8', newline='\n').write(line.replace('\n', ' ') + '\n')


def read_heart():
    """00_心跳.md → {'時間':…, '狀態':…, '現在在做':…, '上一輪結果':…};讀不到 → {}。"""
    try:
        text = open(p(HEART_REL), encoding='utf-8').read()
    except OSError:
        return {}
    out = {}
    for ln in text.split('\n'):
        k, sep, v = ln.partition(':')
        if sep:
            out[k.strip()] = v.strip()
    return out


def _ts(s):
    try:
        return datetime.datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def judge_dead(h, at=None):
    """017 第一項判準:狀態「開工」且 現在 − 心跳時間 > DEAD_SEC ⇒ 疑似死亡。回傳 (死了沒, 沒動幾秒)。
    時間讀不懂而狀態是開工 → 判死(不得當成還在跑)。"""
    if h.get('狀態') != '開工':
        return False, None
    t, n = _ts(h.get('時間')), _ts(at or now())
    if t is None or n is None:
        return True, None
    age = (n - t).total_seconds()
    return age > DEAD_SEC, age


def avail_mem():
    """可用 / 總實體記憶體(MB);查不到 → None(不得猜數字)。"""
    class MS(ctypes.Structure):
        _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
                    ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                    ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                    ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                    ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
    try:
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            return None
        return '可用 %d MB / 總 %d MB' % (m.ullAvailPhys // 2**20, m.ullTotalPhys // 2**20)
    except Exception:
        return None


def pid_alive(pid):
    try:
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, int(pid))          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return bool(ok) and code.value == 259               # STILL_ACTIVE
    except Exception:
        return None


# ---------- current 檔(017 第三項) ----------

def read_current():
    try:
        return json.load(open(CURRENT, encoding='utf-8'))
    except (OSError, ValueError):
        return None


def write_current(d):
    os.makedirs(os.path.dirname(CURRENT), exist_ok=True)
    tmp = CURRENT + '.tmp'
    json.dump(d, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
    os.replace(tmp, CURRENT)


def drop_current():
    try:
        os.remove(CURRENT)
    except OSError:
        pass


def periodic_beat():
    """週期心跳:只改時間與現在在做,狀態維持開工,上一輪結果照舊;可用記憶體記進 CURRENT。"""
    h = read_heart()
    cur = read_current() or {}
    doing = cur.get('item') or h.get('現在在做') or '不明'
    if cur:
        cur.update(mem=avail_mem() or '記憶體未知', mem_at=now(), mem_when='週期心跳')
        write_current(cur)
    beat('開工', doing, h.get('上一輪結果', last_result()))


def prev_death():
    """017 第二項:上一輪死了 → 心跳帳記一行並回傳 {'doing','at'};沒死 → None。"""
    h = read_heart()
    dead, age = judge_dead(h)
    if not dead:
        return None
    doing, at = h.get('現在在做', '不明'), h.get('時間', '不明')
    cur = read_current()
    if cur:
        alive = pid_alive(cur.get('pid', 0))
        extra = ' current:項目「%s」起 %s,pid %s(現在%s);最後記錄的記憶體 %s(%s,%s) |' % (
            cur.get('item', '不明'), cur.get('start', '不明'), cur.get('pid', '不明'),
            {True: '還在', False: '已不在', None: '查不到'}[alive],
            cur.get('mem', '記憶體未知'), cur.get('mem_when', '時機不明'), cur.get('mem_at', '時間不明'))
    else:
        extra = ' current 檔不在 |'
    log_line('| %s | 上一輪無聲死亡 | 死在:%s | 最後心跳:%s,沒有收工行 |%s' % (now(), doing, at, extra))
    return {'doing': doing, 'at': at}


def last_result():
    try:
        return open(os.path.join(LOCKDIR, 'last_result.txt'), encoding='utf-8').read().strip() or '無紀錄'
    except OSError:
        return '無紀錄(第一輪)'


def save_result(r):
    open(os.path.join(LOCKDIR, 'last_result.txt'), 'w', encoding='utf-8', newline='\n').write(r + '\n')


# ---------- 往來 035 第二項:進度四行 / 空轉警報 / 入口檔活不活(043 線二第 2~4 步) ----------

PROG_REL = r'3_過程\進度_輪_歷史.jsonl'
ASK_REL = r'3_過程\要Jim出手.md'
ASK_DONE_REL = r'3_過程\要Jim出手_已撤.md'
STALL_ROUNDS = 3                 # 00_制度_指揮中心.md 1-3「門檻:連續幾圈沒動 >= 3」(Jim 2026-09-03 13:11)
ASK_HEAD = ('# 要 Jim 出手(門鈴寫;取代已死的 `出手訊息.md` 的角色)\n\n'
            '> 往來 035 第二項第 2 點:一則一列五格。判準只准是 key,key 要在 `tools\\doorbell.py` 的 `CHECKS` 查得到;'
            '查不到 ⇒ 當場 raise。判準成立 ⇒ 那一則不貼,連同幾點撤的、實得是什麼記進 `要Jim出手_已撤.md`(撤掉不等於刪掉)。\n\n'
            '| 編號 | 訊息逐字 | 機械判準 key | 出處 | 撤了沒 |\n|---|---|---|---|---|\n')
ASK_DONE_HEAD = ('# 要 Jim 出手 · 已撤(append,不覆寫)\n\n'
                 '| 編號 | 訊息逐字 | 機械判準 key | 出處 | 撤的時間 | 撤的實得 |\n|---|---|---|---|---|---|\n')
# 入口檔活不活(035 第二項第 3 點):檔 → 門檻秒數。00_心跳.md 狀態不是「開工」時(收工 / 佇列空 / 需要 Jim 介入),
# 兩輪之間本來就隔一個門鈴間隔(30 分)⇒ 門檻加一個間隔,否則每一輪開場都會假紅(執行端判法,回報交中樞看)。
ENTRY_CHECK = [(HEART_REL, 600), (QUEUE_REL, 48 * 3600)]
ROUND_GAP_SEC = 30 * 60


def queue_steps(text):
    """「現在的位置」表 → {線: 還剩幾步(int)};讀不出數字的線不算(不當成 0)。"""
    m = re.search(r'^## 現在的位置\s*$(.*?)(?=^## |\Z)', text, re.M | re.S)
    if not m:
        return {}
    rows = [r for r in m.group(1).split('\n') if r.startswith('|')]
    if len(rows) < 2:
        return {}
    head = [c.strip() for c in rows[0].strip('|').split('|')]
    if '還剩幾步' not in head:
        return {}
    j = head.index('還剩幾步')
    line = head.index('線') if '線' in head else 0
    out = {}
    for r in rows[2:]:
        cells = [c.strip() for c in r.strip('|').split('|')]
        if len(cells) > max(j, line):
            n = remaining(cells[j])
            if n is not None:
                out[cells[line].replace('*', '')] = n
    return out


CK_REL = r'3_過程\檢查點帳.md'
TEN = 10                         # 043 第五項第 4 點:每 10 輪寫一行;連續 3 次寫不出 ⇒ 警報三件(035 第四項第 3 點)


def checkpoint_names():
    """檢查點帳每一筆(三件齊才寫得進去 = 可驗產出)的「編號 子項」,照帳上順序。"""
    out = []
    try:
        for ln in open(p(CK_REL), encoding='utf-8'):
            m = re.match(r'^\|\s*(\d+)\s*\|[^|]*\|\s*([^|]+?)\s*\|', ln)
            if m:
                out.append('%s %s' % (m.group(1), m.group(2)))
    except OSError:
        pass
    return out


def ten_round_check(recs):
    """每滿 10 輪一次:這 10 輪新增的檢查點(可驗產出)寫進心跳帳;回 (這次是不是第 10 輪, 連續幾次寫不出)。"""
    n = len(recs)
    if n == 0 or n % TEN:
        return False, None
    now_ck = recs[-1].get('ck') or []
    old_ck = (recs[-TEN - 1].get('ck') or []) if n > TEN else (recs[0].get('ck') or [])   # 第一個十輪:跟第 1 輪比
    new = [c for c in now_ck if c not in set(old_ck)]
    streak_f = os.path.join(LOCKDIR, 'ten_empty.txt')
    try:
        k = int(open(streak_f, encoding='utf-8').read().strip() or 0)
    except (OSError, ValueError):
        k = 0
    k = 0 if new else k + 1
    open(streak_f, 'w', encoding='utf-8', newline='\n').write('%d\n' % k)
    log_line('| %s | 十輪產出 | 第 %d~%d 輪新增檢查點 %d 筆:%s | 連續寫不出 %d 次(往來 043 第五項第 4 點) |'
             % (now(), n - TEN + 1, n, len(new), ('、'.join(new)[:300] or '寫不出可驗產出').replace('|', '/'), k))
    return True, k


def ten_empty():
    try:
        return int(open(os.path.join(LOCKDIR, 'ten_empty.txt'), encoding='utf-8').read().strip() or 0)
    except (OSError, ValueError):
        return 0


def prog_records():
    out = []
    try:
        for ln in open(p(PROG_REL), encoding='utf-8'):
            ln = ln.strip()
            if ln:
                out.append(json.loads(ln))
    except OSError:
        pass
    return out


def prog_summary(recs):
    """→ (X, Y, 上一次往前走的時間, 連續幾輪沒動);沒有紀錄 → None。
    「往前走」= X 比前一筆大;第一筆算往前走(035:第一次建表兩格都寫本次,連續 = 0)。"""
    if not recs:
        return None
    k = 0
    for i in range(1, len(recs)):
        if recs[i]['X'] > recs[i - 1]['X']:
            k = i
    return recs[-1]['X'], recs[-1]['Y'], recs[k]['at'], len(recs) - 1 - k


def progress_round(rid):
    """一輪一筆:Y = 每條線第一次看到的「還剩幾步」(之後變大 ⇒ 中樞改了母體,照新值)之和,X = Σ(該線總數 − 現在剩幾步)。"""
    try:
        steps = queue_steps(open(p(QUEUE_REL), encoding='utf-8').read())
    except OSError:
        steps = {}
    recs = prog_records()
    tot = dict(recs[-1].get('tot', {})) if recs else {}
    for n, r in steps.items():
        if n not in tot or r > tot[n]:
            tot[n] = r
    tot = {n: t for n, t in tot.items() if n in steps}
    y = sum(tot.values())
    x = sum(tot[n] - steps[n] for n in steps)
    rec = {'round': rid, 'X': x, 'Y': y, 'at': now(), 'rem': steps, 'tot': tot, 'ck': checkpoint_names()}
    with open(p(PROG_REL), 'a', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return prog_summary(recs + [rec])


def progress_lines(doing):
    """Jim 1-2 四行,順序照他逐字不得換。還沒有任何一輪的紀錄 → 照實寫「還沒有紀錄」,不編數字。"""
    s = prog_summary(prog_records())
    if s is None:
        return '進度:還沒有紀錄\n上一次數字往前走:還沒有紀錄\n連續幾輪沒動:還沒有紀錄\n現在在做:%s\n' % doing
    return '進度:總計 %d / %d\n上一次數字往前走:%s\n連續幾輪沒動:%d\n現在在做:%s\n' % (s[0], s[1], s[2], s[3], doing)


def _chrome_auth_ok():
    import importlib.util
    path = os.path.join(HERE, 'close_chrome_038.py')
    if not os.path.exists(path):                      # 測試把本檔拷到暫存夾跑時指回真的那一支
        path = os.path.join(WORK, 'tools', 'close_chrome_038.py')
    spec = importlib.util.spec_from_file_location('close_chrome_038', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.check_auth()


# 機械判準:key → 函式(ctx) 回 (成立了沒, 實得一句)。成立 = 這則訊息該撤。
CHECKS = {
    'progress_stalled': lambda ctx: (ctx['streak'] < STALL_ROUNDS, '連續幾輪沒動 = %d' % ctx['streak']),
    'heavy1_need_chrome': lambda ctx: _chrome_auth_ok(),
    'ten_rounds_no_output': lambda ctx: (ctx['ten_empty'] < 3, '連續寫不出可驗產出的十輪 = %d 次' % ctx['ten_empty']),
}


def ask_rows():
    """要Jim出手.md → [ [編號, 訊息, key, 出處, 撤了沒], ... ](只認五格的資料列)。"""
    try:
        text = open(p(ASK_REL), encoding='utf-8').read()
    except OSError:
        return []
    out = []
    for ln in text.split('\n'):
        if not ln.startswith('|') or ln.startswith('|---'):
            continue
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        if len(cells) == 5 and cells[0] != '編號':
            out.append(cells)
    return out


def ask_write(rows):
    body = ASK_HEAD + ''.join('| %s |\n' % ' | '.join(r) for r in rows)
    open(p(ASK_REL), 'w', encoding='utf-8', newline='\n').write(body)


def ask_review(ctx):
    """每一則照 key 判;key 不在 CHECKS ⇒ 當場 raise(035 第二項第 2 點)。成立的搬去已撤。回剩下的列。"""
    rows = ask_rows()
    keep, gone = [], []
    for r in rows:
        if r[2] not in CHECKS:
            raise KeyError('要Jim出手.md 第 %s 則的判準 key「%s」不在 CHECKS 裡(往來 035 第二項第 2 點:當場 raise)' % (r[0], r[2]))
        ok, why = CHECKS[r[2]](ctx)
        (gone if ok else keep).append((r, why))
    if gone:
        f = p(ASK_DONE_REL)
        if not os.path.exists(f):
            open(f, 'w', encoding='utf-8', newline='\n').write(ASK_DONE_HEAD)
        with open(f, 'a', encoding='utf-8', newline='\n') as fh:
            for r, why in gone:
                fh.write('| %s | %s | %s | %s | %s | %s |\n' % (r[0], r[1], r[2], r[3], now(), why.replace('|', '/')))
                log_line('| %s | 要Jim出手 撤 | %s %s | %s |' % (now(), r[0], r[2], why.replace('|', '/')))
        ask_write([r for r, _ in keep])
    return [r for r, _ in keep]


def ask_post(key, msg, src, rows):
    n = 1 + max([int(r[0][2:]) for r in rows if re.match(r'^J-\d+$', r[0])] + [0])
    for f in (ASK_DONE_REL,):
        try:
            n = max(n, 1 + max([int(x) for x in re.findall(r'^\| J-(\d+) ', open(p(f), encoding='utf-8').read(), re.M)] + [0]))
        except OSError:
            pass
    rows = rows + [['J-%03d' % n, msg.replace('|', '/'), key, src, '未撤']]
    ask_write(rows)
    log_line('| %s | 要Jim出手 貼 | J-%03d %s | %s |' % (now(), n, key, msg.replace('|', '/')))
    return rows


def demoted():
    try:
        return json.load(open(os.path.join(LOCKDIR, 'demoted.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return []


def save_demoted(v):
    json.dump(v, open(os.path.join(LOCKDIR, 'demoted.json'), 'w', encoding='utf-8'), ensure_ascii=False)


def _bare(doing):
    """卡在哪一項 ≠ 待中樞裁存量 / 乾淨資料變大:把開場加的尾巴拿掉再拿去當「卡在」(往來 050 第二、四項)。"""
    while True:
        s = re.sub(r'[\(（](?:待中樞裁(?:還剩|清單讀不到)|乾淨資料變大|上一輪逾時收掉)[^\)）]*[\)）]$', '', doing)
        if s == doing:
            return s
        doing = s


CLEAN_RELS = ('00_現在狀態.md', '00_任務順序.md')   # 往來 050 第四項:這兩份每輪只能持平或變小


def _longest_growth(old, new):
    """哪一格變長:逐行比,取長大最多的那一行;表格列再比到第幾格。回 (行號, 第幾格或 None, 多幾 b, 開頭字)。"""
    import difflib
    a, b = old.split('\n'), new.split('\n')
    best = None
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal':
            continue
        for k in range(j1, j2):
            o = a[i1 + (k - j1)] if op == 'replace' and i1 + (k - j1) < i2 else ''
            g = len(b[k].encode('utf-8')) - len(o.encode('utf-8'))
            if best is None or g > best[2]:
                cell = None
                if o.startswith('|') and b[k].startswith('|'):
                    oc, nc = o.split('|'), b[k].split('|')
                    if len(oc) == len(nc):
                        d = [len(nc[c].encode('utf-8')) - len(oc[c].encode('utf-8')) for c in range(len(nc))]
                        cell = d.index(max(d))
                best = (k + 1, cell, g, b[k].strip()[:24])
    return best


def clean_growth(save=True):
    """往來 050 第四項:跟上一輪開場比 byte 數;變大 ⇒ 回一句(變大多少、哪一格變長),持平 / 變小 ⇒ ''。
    上一輪的副本存 LOCKDIR\\clean_prev\\(不進 DC、不進 repo);第一次沒有副本 ⇒ 只存不比。"""
    prev = os.path.join(LOCKDIR, 'clean_prev')
    out = []
    for rel in CLEAN_RELS:
        try:
            new = open(p(rel), encoding='utf-8').read()
        except OSError:
            out.append('%s 讀不到' % rel)
            continue
        f = os.path.join(prev, rel)
        try:
            old = open(f, encoding='utf-8').read()
        except OSError:
            old = None
        if old is not None:
            nb, ob = len(new.encode('utf-8')), len(old.encode('utf-8'))
            if nb > ob:
                g = _longest_growth(old, new)
                where = ('第 %d 行%s「%s…」+%d b' % (g[0], '' if g[1] is None else ' 第 %d 格' % g[1], g[3], g[2])) if g else '指不到哪一行'
                out.append('%s %d → %d b 多 %d b,最長的一處:%s' % (rel, ob, nb, nb - ob, where))   # 尾巴裡不得有括號(_bare 靠括號剝)
        if save:
            os.makedirs(prev, exist_ok=True)
            open(f, 'w', encoding='utf-8', newline='').write(new)
    return ('(乾淨資料變大:%s;往來 050 第四項)' % ';'.join(out)) if out else ''


_GROWTH = ''


def opening(doing):
    """開場心跳的「現在在做」:待中樞裁存量(050 第二項)+ 乾淨資料變大(050 第四項)。"""
    return with_pending(doing) + _GROWTH


def finish(state, doing, res, line=None):
    """一輪的收場:記一筆進度 → 空轉警報(1-3 三件,順序不得換)→ 寫收場心跳。"""
    clear_note()                                      # 往來 055 第二項第 2 點:正常收工才拿掉括號
    rid = now()
    s = progress_round(rid)
    streak = s[3] if s else 0
    tenth, k = ten_round_check(prog_records())
    ctx = {'streak': streak, 'ten_empty': ten_empty()}
    try:
        rows = ask_review(ctx)
    except Exception as e:                            # 往來 052 第 83 筆:例外照實記進心跳帳,收工心跳與 save_result 照樣寫
        log_line('| %s | 收場 ask_review 例外 | %s: %s | 照樣往下寫收工心跳與 save_result(往來 052 第 83 筆) |'
                 % (now(), type(e).__name__, str(e).replace('|', '/').replace('\n', ' ')[:400]))
        rows = ask_rows()
    if tenth and k is not None and k >= 3 and k % 3 == 0:   # 043 第五項第 4 點 / 035 第四項第 3 點:連續 3 次寫不出 ⇒ 警報三件
        stuck = line or _bare(read_heart().get('現在在做') or doing)
        rows = ask_post('ten_rounds_no_output', '連續 %d 個十輪寫不出可驗產出(檢查點帳沒有新增),卡在 %s' % (k, stuck),
                        '往來 043 第五項第 4 點;035 第四項第 3 點', rows)                                         # 1
        beat('需要 Jim 介入:%s' % stuck, doing, res)                                                            # 2
        if line:                                                                                               # 3
            d = demoted()
            if line not in d:
                save_demoted(d + [line])
        return
    if streak >= STALL_ROUNDS:
        stuck = line or _bare(read_heart().get('現在在做') or doing)
        # 每滿 3 輪沒動才觸發一次(第 3、6、9…輪):換上來的下一項也給它 3 輪,不是一換上來就跟著被排到最後
        fire = streak % STALL_ROUNDS == 0
        if fire:                                                                                                       # 1
            ask_post('progress_stalled', '卡住三圈:卡在 %s,連續 %d 輪沒動(進度 %d / %d 自 %s 起沒有往前走)'
                     % (stuck, streak, s[0], s[1], s[2]), '往來 035 第二項第 2 點;`00_制度_指揮中心.md` 1-3', rows)
        beat('需要 Jim 介入:%s' % stuck, doing, res)                                                                    # 2
        if fire and line:                                                                                              # 3
            d = demoted()
            if line not in d:
                save_demoted(d + [line])
        return
    if demoted():
        save_demoted([])                              # 判準成立(又往前走了)⇒ 排到最後的那一項回原位
    beat(state, doing, res)


PENDING_REL = r'5_產出\待中樞裁_20261017起.md'


def hub_pending():
    """往來 050 第二項:待中樞裁存量。主筆 `| N |` 沒有對應 `| N-裁 |` 列、段·項欄也不是「已裁」⇒ 算還沒裁。
    回 (還剩幾筆, 最早那一筆的號, 那一筆的日期);讀不到清單 → None。
    日期 = 該筆段·項欄第一個「往來 NNN」那則中樞工單檔名上的日期;指不到 → 「日期不明」(不猜)。"""
    try:
        t = open(p(PENDING_REL), encoding='utf-8').read()
    except OSError:
        return None
    main, ruled = {}, set()
    for line in t.split('\n'):
        m = re.match(r'^\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|', line)
        if not m:
            continue
        k = m.group(1)
        if re.fullmatch(r'\d+', k):
            main[int(k)] = m.group(2)
        elif re.fullmatch(r'\d+-裁', k):
            ruled.add(int(k[:-2]))
    pend = [n for n in sorted(main) if n not in ruled and not main[n].startswith('已裁')]
    if not pend:
        return 0, None, None
    first = pend[0]
    day = '日期不明'
    m = re.search(r'往來\s*(\d{3})', main[first])
    if m:
        ch = p(CHANNEL_REL)
        for d in (ch, os.path.join(ch, '_已結案')):
            try:
                names = os.listdir(d)
            except OSError:
                continue
            hit = [n for n in names if re.match(r'^%s_中樞_.*_(\d{8})\.md$' % m.group(1), n)]
            if hit:
                s = re.search(r'_(\d{8})\.md$', hit[0]).group(1)
                day = '%s-%s-%s' % (s[:4], s[4:6], s[6:])
                break
    return len(pend), first, day


def with_pending(doing):
    """往來 050 第二項:待中樞裁非空 ⇒ 心跳「現在在做」寫出還剩幾筆、最早一筆哪一天。"""
    r = hub_pending()
    if r is None:
        return '%s(待中樞裁清單讀不到:%s)' % (doing, PENDING_REL)
    if r[0] == 0:
        return doing
    return '%s(待中樞裁還剩 %d 筆,最早第 %d 筆 %s;往來 050 第二項)' % (doing, r[0], r[1], r[2])


def entry_check():
    """035 第二項第 3 點:每輪開場量入口檔 mtime,超過門檻 ⇒ 判死、心跳帳記一行。回 [判死的檔]。"""
    dead = []
    t = time.time()
    h = read_heart()
    for rel, lim in ENTRY_CHECK:
        try:
            age = t - os.path.getmtime(p(rel))
        except OSError:
            log_line('| %s | 入口檔判死 | %s 不存在 | 往來 035 第二項第 3 點 |' % (now(), rel))
            dead.append(rel)
            continue
        if rel == HEART_REL and h.get('狀態') != '開工':
            lim += ROUND_GAP_SEC
        if age > lim:
            log_line('| %s | 入口檔判死 | %s 已 %d 分鐘沒更新(門檻 %d 分) | 往來 035 第二項第 3 點 |'
                     % (now(), rel, age // 60, lim // 60))
            dead.append(rel)
    return dead


# ---------- 鎖 ----------

_MY_EPOCH = None                                      # 本行程拿到的是第幾把鎖(往來 055 第二項)


def lock_epoch():
    """往來 055 第二項:現在用第幾把輪鎖(LOCKDIR\\round_epoch.txt;沒有 = 0 = 原本的 round.lock)。"""
    try:
        return int(open(os.path.join(LOCKDIR, 'round_epoch.txt'), encoding='utf-8').read().strip() or 0)
    except (OSError, ValueError):
        return 0


def take_lock():
    """拿到 → 回傳開著的檔案(行程活著就一直持有);拿不到 → None。"""
    global _MY_EPOCH
    os.makedirs(LOCKDIR, exist_ok=True)
    n = lock_epoch()
    fh = open(os.path.join(LOCKDIR, 'round.lock' if n == 0 else 'round.%d.lock' % n), 'a+b')
    try:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        fh.close()
        return None
    _MY_EPOCH = n
    return fh


NOTE_NAME = 'timeout_note.json'


def read_note():
    try:
        return json.load(open(os.path.join(LOCKDIR, NOTE_NAME), encoding='utf-8'))
    except (OSError, ValueError):
        return None


def note_suffix(doing):
    """往來 055 第二項第 2 點:收掉過 ⇒「現在在做」尾巴加一句,直到下一輪正常收工。"""
    n = read_note()
    if not n:
        return ''
    s = '(上一輪逾時收掉,見心跳帳 %s)' % n.get('at', '時間不明')
    return '' if s in doing else s


def clear_note():
    """finish() 開頭呼叫:收掉的那一輪自己不清;之後(同一把鎖或更新的鎖)正常收工的那一輪才清。
    被收掉的舊行程(鎖比較舊)晚點收工也不清。"""
    n = read_note()
    if not n or n.get('pid') == os.getpid() or _MY_EPOCH is None or _MY_EPOCH < n.get('epoch', 0):
        return
    try:
        os.remove(os.path.join(LOCKDIR, NOTE_NAME))
    except OSError:
        pass


def holder_start(h):
    """holder.txt「誰 / pid N / ISO 時間」→ (誰, pid, 開始時間);讀不懂的欄回 None。"""
    parts = [x.strip() for x in h.split(' / ')]
    if len(parts) < 3:
        return None, None, None
    m = re.match(r'pid (\d+)$', parts[-2])
    return ' / '.join(parts[:-2]), (int(m.group(1)) if m else None), _ts(parts[-1])


def watchdog():
    """往來 055 第二項第 1 點:輪鎖被「排程輪」持有超過 STUCK_SEC ⇒ 心跳帳記一行、換一把新鎖、回傳開著的新鎖;
    沒逾時 / 不是排程輪 / 時間讀不懂 → None(照舊判疊跑)。不殺任何行程。"""
    h = holder()
    who, pid, t = holder_start(h)
    n = _ts(now())
    if who != '排程輪' or t is None or n is None:
        return None
    age = (n - t).total_seconds()
    if age <= STUCK_SEC:
        return None
    doing = (read_heart().get('現在在做') or '不明').replace('|', '/')
    log_line('| %s | 上一輪逾時收掉 | 開始時間:%s / 已跑 %d 分鐘 / 持鎖 pid %s / 最後一次 beat 的「現在在做」逐字:%s '
             '| 只換新鎖、沒有殺任何行程;門檻 %d 分(往來 055 第二項) |'
             % (now(), t.isoformat(), age // 60, pid if pid is not None else '不明', doing, STUCK_SEC // 60))
    e = lock_epoch() + 1
    open(os.path.join(LOCKDIR, 'round_epoch.txt'), 'w', encoding='utf-8', newline='\n').write('%d\n' % e)
    fh = take_lock()
    if fh is None:                                    # 新鎖被別人先拿走:照疊跑
        return None
    with open(os.path.join(LOCKDIR, NOTE_NAME), 'w', encoding='utf-8') as f:
        json.dump({'at': n.strftime('%H:%M'), 'pid': os.getpid(), 'epoch': e}, f, ensure_ascii=False)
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
    '重活(_協定.md 五 A-4 封閉清單:全機或全樹掃描 / 十段安裝演練 / 一次讀超過 1 萬個檔 / 瀏覽器逐格驗收)一律經 '
    'python tools\\heavy.py run <類 1/2/3/4> <名稱> -- <命令> 起;它 exit 75(記憶體不足,延到下一輪)⇒ 本輪結束,'
    '不得自己重開、不得改用不經 heavy.py 的方式跑;'
    '它 exit 76(同一件連續 3 輪記憶體不足,已寫【未解】回報交中樞,A-4 第 6 條)⇒ 不停在那一項,接佇列的下一件。'
    '分段的重活(A-4 第 5 條)被砍之後,下一輪從下一段接著跑,不從頭來。'
)


def dispatch(task_line, logname):
    if DISPATCH != 'claude':
        return '過', '只掃描未派工(DOORBELL_DISPATCH=%s)' % DISPATCH
    os.makedirs(os.path.join(LOCKDIR, 'logs'), exist_ok=True)
    lp = os.path.join(LOCKDIR, 'logs', logname)
    env = dict(os.environ, DOORBELL_CHILD='1',
               ATLAS_LEAK_VOCAB=r'D:\smartpn-secrets\leak_vocab.txt',
               ATLAS_RECON_DIR=r'D:\smartpn-secrets\real_db_for_recon')
    exe = [sys.executable, CLAUDE] if CLAUDE.lower().endswith('.py') else [CLAUDE]
    with open(lp, 'w', encoding='utf-8', errors='replace') as out:
        try:
            child = subprocess.Popen(exe + ['-p', PROMPT % {'dc': DC, 'task': task_line},
                                            '--permission-mode', 'bypassPermissions'],
                                     cwd=WORK, stdout=out, stderr=subprocess.STDOUT, env=env,
                                     creationflags=0x08000000)   # CREATE_NO_WINDOW
        except OSError as e:
            return '不過', '派工起不來:%s' % e
        write_current({'pid': child.pid, 'item': '開場(讀協定與工單)', 'start': now(), 'round_log': logname,
                       'mem': avail_mem() or '記憶體未知', 'mem_at': now(), 'mem_when': '派工起點'})
        t0 = time.time()
        nxt = t0 + BEAT_SEC
        while True:
            try:
                rc = child.wait(timeout=max(0.2, min(5.0, nxt - time.time())))
                break
            except subprocess.TimeoutExpired:
                pass
            if time.time() - t0 > ROUND_TIMEOUT:
                child.kill()                          # 只停自己派的這一支,不連帶(不得 /T)
                child.wait()
                drop_current()
                return '不過', '派工超過 %d 小時被停(log %s)' % (ROUND_TIMEOUT // 3600, logname)
            if time.time() >= nxt and child.poll() is None:
                periodic_beat()                       # 017 第一項:claude 還活著才寫
                nxt += BEAT_SEC
    if rc == 0:
        drop_current()
        return '過', 'claude 結束 exit 0(log %s)' % logname
    return None, 'claude 異常結束 exit %d,pid %d(log %s)' % (rc, child.pid, logname)


# ---------- 入口 ----------

def round_():
    fh = take_lock()
    if fh is None:
        fh = watchdog()                               # 往來 055 第二項:持鎖超過 STUCK_SEC ⇒ 換新鎖照常開工
    if fh is None:
        log_line('| %s | 疊跑 | 持鎖者:%s | 本輪直接結束,00_心跳.md 未動;唯讀掃到未回報:%s |'
                 % (now(), holder(), '、'.join(unreplied()) or '無'))
        return 0
    set_holder('排程輪')
    dead = prev_death()                               # 017 第二項:掃編號之前先判上一輪
    entry_check()                                     # 035 第二項第 3 點:入口檔活不活
    global _GROWTH
    _GROWTH = clean_growth()                          # 050 第四項:兩份乾淨資料跟上一輪開場比,變大 ⇒ 寫進開場心跳
    prev = last_result()
    if dead:
        prev = '不過:上一輪無聲死亡,死在 %s(最後心跳 %s)' % (dead['doing'], dead['at'])
    nums = unreplied()
    streak = empty_streak()
    rechecked = False
    if not nums and streak >= 2:                      # 023 第二項:連續兩輪佇列空 ⇒ 第三輪開場先重讀往來資料夾與佇列各一次
        nums = unreplied()
        rechecked = True
    stamp = now().replace(':', '').replace('-', '')[:15]
    redo = ''
    if dead:
        redo = ('上一輪無聲死亡:死在「%s」(最後心跳 %s,沒有收工行)。那一項從頭重做,'
                '不得把上一輪做到一半留下的檔案或紀錄當成做完。' % (dead['doing'], dead['at']))
    if nums:
        doing = '往來 %s(未回報,照協定執行)' % '、'.join(nums)
        beat('開工', opening(doing), prev)
        ok, why = dispatch('本輪找到未回報的中樞編號:%s。%s' % ('、'.join(nums), redo), 'round_%s.log' % stamp)
        if ok is None:
            return died(fh, why)
        res = '%s:%s' % (ok, why)
        finish('收工', '無', res)
    else:
        q = read_queue()
        if rechecked and not q:
            q = read_queue()
        if isinstance(q, list) and len(q) > 1:        # 035 第二項第 2 點之 3:空轉三輪的那一項排到最後
            d = demoted()
            q = [x for x in q if x not in d] + [x for x in q if x in d]
        if q is None:
            beat('開工', opening('讀 00_任務順序.md'), prev)
            res = '不過:00_任務順序.md 讀不到「現在的位置 / 在等誰」,無法判斷佇列'
            finish('收工', '無', res)
        elif isinstance(q, tuple):                    # 027 RD-3:封閉清單以外的字面 ⇒ 擋下回報,不猜
            beat('開工', opening('讀 00_任務順序.md'), prev)
            res = ('不過:00_任務順序.md「在等誰」欄有封閉清單(Jim / 中樞 / 執行端 / 不等任何人 / 暫停)以外的字面,'
                   '或可做的線「急」不是 1~9 整數(往來 043 第一項):%s;'
                   '不派工、也不當成沒事做,待中樞改表' % '、'.join(q[1]))
            log_line('| %s | 擋下 | 在等誰字面不在封閉清單 / 急欄不合 | %s |' % (now(), '、'.join(q[1])))
            finish('收工', '無', res)
        elif q:
            doing = '佇列:%s(執行端可做;其餘可做:%s)' % (q[0], '、'.join(q[1:]) or '無')
            beat('開工', opening(doing), prev)
            ok, why = dispatch('往來資料夾沒有未回報的編號。接 DC\\00_任務順序.md 的佇列,'
                               '取「現在的位置」表還有剩餘步數、「在等誰」字首不是 Jim / 中樞 / 暫停 的線,照「急」由小到大、同急由上而下的第一條'
                               '(往來 027 第一項:看下一件事誰做;028 第一項:暫停線不得派;043 第一項:照急排):%s'
                               '(其餘執行端可做的線:%s)。做完把那一列的「還剩幾步」改掉。'
                               '那幾條線還有剩餘步數就不得寫「佇列空」。%s'
                               % (q[0], '、'.join(q[1:]) or '無', redo), 'round_%s.log' % stamp)
            if ok is None:
                return died(fh, why)
            res = '%s:%s' % (ok, why)
            finish('收工', '無', res, line=q[0])
        else:
            if rechecked:
                log_line('| %s | 已複查 | 連續 %d 輪佇列空,本輪開場重讀往來資料夾與 00_任務順序.md 各一次 | 仍然空 |'
                         % (now(), streak))
            res = '過:沒有未回報編號,佇列裡沒有執行端可做(在等誰字首不是 Jim / 中樞 / 暫停)且還有剩餘步數的線'
            # 往來 035 第四項第 1 點:沒有事做 ⇒ 只跑 preflight 第 3、5、12 項,其餘十六項跳過;結果記心跳帳
            log_line('| %s | 佇列空 · 簡化自檢 | %s | 其餘十六項跳過 |' % (now(), simple_selfcheck()))
            finish('佇列空', opening('無'), prev)   # 往來 050 第二項:佇列空輪沒有開場心跳,存量寫在這一行
            save_empty_streak(streak + 1)
            save_result(res)
            fh.close()
            return 0
    save_empty_streak(0)
    save_result(res)
    fh.close()
    return 0


def died(fh, why):
    """派出去的 claude 異常結束:不寫收工(心跳停在開工,過 DEAD_SEC 由下一輪判死並接手)、不刪 CURRENT。"""
    cur = read_current()
    if cur is not None:                               # 017 第三項「當時的可用記憶體」:死後幾秒內就量,最接近當時
        cur.update(mem=avail_mem() or '記憶體未知', mem_at=now(), mem_when='發現 claude 結束當下')
        write_current(cur)
    log_line('| %s | 派工中斷 | %s | 00_心跳.md 留在「開工」不寫收工;CURRENT 不刪,下一輪判死後接手 |' % (now(), why))
    save_result('不過:' + why)
    fh.close()
    return 1


def hold(who):
    fh = take_lock()
    if fh is None:
        print('拿不到輪鎖:%s' % holder(), flush=True)
        return 1
    set_holder(who)
    log_line('| %s | 互動持鎖 | %s | 排程輪在此期間會疊跑結束 |' % (now(), who))
    print('持鎖:%s(停掉本行程即放鎖)' % who, flush=True)
    while True:
        time.sleep(BEAT_SEC)
        hold_beat()


def hold_beat():
    """往來 057 第 39 筆:互動持鎖期間也每 BEAT_SEC 刷新心跳時間,與排程輪一致(017 第一項)。
    只在心跳狀態是「開工」時刷新,狀態、現在在做、上一輪結果照舊;收工 / 佇列空不動(不會被判死,不必刷)。"""
    h = read_heart()
    if h.get('狀態') == '開工':
        beat('開工', h.get('現在在做') or '不明', h.get('上一輪結果', last_result()))


def main(argv):
    if sys.stdout is not None:                    # pythonw(排程)沒有 stdout
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if len(argv) >= 2 and argv[0] == '--hold':
        return hold(argv[1])
    if len(argv) >= 3 and argv[0] == '--beat':
        last = argv[3] if len(argv) >= 4 else last_result()
        if os.environ.get('DOORBELL_CHILD') == '1':   # 017 第三項:派出去的 claude 每開始一項先記進 CURRENT
            cur = read_current()
            if cur is not None:
                cur.update(item=argv[2], start=now())
                write_current(cur)
        beat(argv[1], argv[2], last)
        return 0
    if argv and argv[0] == '--judge':             # 017 第一項判準,唯讀:中樞 / 驗收用
        h = read_heart()
        dead, age = judge_dead(h)
        print('%s|%s|%s|%s' % ('疑似死亡' if dead else '不判死', h.get('狀態', '無心跳'), h.get('時間', ''),
                                '' if age is None else int(age)))
        return 0
    if argv and argv[0] == '--scan':
        print(unreplied())
        return 0
    return round_()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

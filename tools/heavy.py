# -*- coding: utf-8 -*-
"""重活排隊(往來 018 第一項,`_協定.md` 五 A-4)。

重活 = 封閉清單三類(不得自行擴充;要加先回報中樞):
  1 全機或全樹掃描(leak gate 含歷史層、密碼字串全掃、dc_snapshot 全量)
  2 十段安裝演練
  3 一次讀超過 1 萬個檔的任何工具

用法:
  python tools\\heavy.py run <類 1/2/3> <名稱> -- <命令 ...>
  python tools\\heavy.py mem          印當下可用記憶體(M-1)

規則(018 A-4):
  1. 同一時間只准一件重活:重活鎖(Windows 檔案鎖,行程結束 OS 自動放)拿不到 ⇒ 排隊等到前一件結束,不並行。
     排隊期間心跳帳記一行「重活排隊」,00_心跳.md 照每 BEAT_SEC 寫「排隊中」。
  2. 拿到鎖、開始之前先量可用記憶體:低於該類門檻(往來 025 第一項:類 1 / 3 = 2048 MB、類 2 / 4 = 900 MB)
     或量不到 ⇒ 不開始,心跳帳記「記憶體不足,延到下一輪」,exit 75(呼叫端照規則結束該輪)。
  5. (025 第二項)分段的重活每段印「第 N 段 / 共 M 段 …」,週期心跳把最新那一段寫進「現在在做」。
  6. (025 第三項)同一名稱連續 3 輪記憶體不足 ⇒ 第 3 輪當輪查根因(吃記憶體最多的行程)、
     寫【未解】回報到 DC\\5_產出\\重活卡三輪\\、心跳帳記「重活卡三輪已回報」、exit 76(接佇列下一件)。
     連續數記在 LOCKDIR\\heavy_lowmem.json;開跑或回報後歸 0。
  3. 進行中每 BEAT_SEC(017 第一項,預設 2 分)寫一次 00_心跳.md,狀態維持「開工」,
     「現在在做」寫明哪一件重活、跑了多久、跑到哪一步(子命令最後一行輸出)。
     門鈴派工時 CURRENT 檔的項目一併改成重活,門鈴自己的週期心跳也寫同一句。
  4. 子命令異常結束(被砍)⇒ 心跳帳記「重活中斷」,**不自動重開**,原 exit 傳回;
     本行程自己被砍 ⇒ 子命令在同一個 Job 物件裡一起結束(不留孤兒),心跳停在開工,
     下一輪門鈴照 017 第二項判「上一輪無聲死亡」。
  子命令整棵行程樹的記憶體峰值(Job 物件 PeakJobMemoryUsed)在結束時記進心跳帳,供調門檻用。

2 GB 與一次一件是中樞定的預設值,不是門檻;改值用環境變數 HEAVY_MIN_MB。
測試用環境變數同 doorbell.py(DOORBELL_DC、DOORBELL_LOCKDIR、DOORBELL_CURRENT、DOORBELL_BEAT_SEC)。
"""
import ctypes
import ctypes.wintypes as W
import datetime
import json
import msvcrt
import re
import os
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import doorbell as DB            # noqa: E402

KINDS = {'1': '全機或全樹掃描', '2': '十段安裝演練', '3': '一次讀超過 1 萬個檔',
         '4': '瀏覽器逐格驗收'}                               # 類 4:往來 025 第一項列名
# A-4 第 2 條(往來 025 第一項取代 018 的一律 2 GB):全機 / 全樹掃描 2048、瀏覽器逐格驗收 / 十段演練 900。
# 類 3(一次讀超過 1 萬個檔)025 沒有列,照原 2048 不動。HEAVY_MIN_MB 有設就全類一律用它(測試用)。
KIND_MIN_MB = {'1': 2048, '2': 900, '3': 2048, '4': 900}
WAIT_POLL = 2.0
EXIT_LOWMEM = 75
EXIT_STUCK = 76                  # A-4 第 6 條:同一件連續 3 輪記憶體不足,已回報,接佇列下一件
STUCK_ROUNDS = 3
SEG_RE = re.compile(r'第 *(\d+) *段 */ *共 *(\d+) *段[^|]{0,40}')


def min_mb(kind):
    env = os.environ.get('HEAVY_MIN_MB')
    return int(env) if env else KIND_MIN_MB.get(kind, 2048)


def avail_mb():
    """可用實體記憶體 MB(與工作管理員「可用」同一個值:GlobalMemoryStatusEx.ullAvailPhys);查不到 → None。"""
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
        return int(m.ullAvailPhys // 2**20)
    except Exception:
        return None


# ---------- Job 物件:本行程死 ⇒ 子行程樹一起死(規則 4 不留孤兒) ----------

class _IO(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in ('r', 'w', 'o', 'rb', 'wb', 'ob')]


class _BASIC(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_longlong), ('PerJobUserTimeLimit', ctypes.c_longlong),
                ('LimitFlags', W.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', W.DWORD),
                ('Affinity', ctypes.c_size_t), ('PriorityClass', W.DWORD), ('SchedulingClass', W.DWORD)]


class _EXT(ctypes.Structure):
    _fields_ = [('Basic', _BASIC), ('Io', _IO), ('ProcessMemoryLimit', ctypes.c_size_t),
                ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t),
                ('PeakJobMemoryUsed', ctypes.c_size_t)]


def _k32():
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.restype = W.HANDLE
    k.OpenProcess.restype = W.HANDLE
    return k


def make_job():
    try:
        k = _k32()
        job = k.CreateJobObjectW(None, None)
        if not job:
            return None
        info = _EXT()
        info.Basic.LimitFlags = 0x2000                    # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not k.SetInformationJobObject(W.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)):
            return None
        return job
    except Exception:
        return None


def attach(job, pid):
    if not job:
        return False
    k = _k32()
    h = k.OpenProcess(0x0100 | 0x0001, False, pid)       # PROCESS_SET_QUOTA | PROCESS_TERMINATE
    if not h:
        return False
    ok = bool(k.AssignProcessToJobObject(W.HANDLE(job), W.HANDLE(h)))
    k.CloseHandle(W.HANDLE(h))
    return ok


def job_peak_mb(job):
    if not job:
        return None
    info = _EXT()
    try:
        if not _k32().QueryInformationJobObject(W.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info), None):
            return None
    except Exception:
        return None
    return int(info.PeakJobMemoryUsed // 2**20)


# ---------- 鎖 ----------

def lock_path():
    return os.path.join(DB.LOCKDIR, 'heavy.lock')


def holder_path():
    return os.path.join(DB.LOCKDIR, 'heavy_holder.txt')


def try_lock():
    os.makedirs(DB.LOCKDIR, exist_ok=True)
    fh = open(lock_path(), 'a+b')
    try:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        fh.close()
        return None
    return fh


def holder():
    try:
        return open(holder_path(), encoding='utf-8').read().strip() or '不明'
    except OSError:
        return '不明'


# ---------- 心跳 ----------

def set_doing(doing):
    """寫 00_心跳.md(狀態開工、上一輪結果照舊);門鈴派工中(CURRENT 在)一併改 CURRENT 的項目,
    門鈴自己的週期心跳才會寫同一句。"""
    cur = DB.read_current()
    if cur is not None:
        cur.update(item=doing)
        DB.write_current(cur)
    h = DB.read_heart()
    DB.beat('開工', doing, h.get('上一輪結果') or DB.last_result())


# ---------- A-4 第 6 條:同一件連續 3 輪記憶體不足 ⇒ 第 3 輪當輪回報 ----------

def stuck_path():
    return os.path.join(DB.LOCKDIR, 'heavy_lowmem.json')


def stuck_load():
    try:
        return json.load(open(stuck_path(), encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def stuck_save(d):
    os.makedirs(DB.LOCKDIR, exist_ok=True)
    json.dump(d, open(stuck_path(), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


PS_TOP = (
    "$ErrorActionPreference='SilentlyContinue';"
    "$all=Get-CimInstance Win32_Process;$by=@{};foreach($x in $all){$by[[int]$x.ProcessId]=$x.Name};"
    "$all|Sort-Object WorkingSetSize -Descending|Select-Object -First 12|ForEach-Object{"
    "$o=Invoke-CimMethod -InputObject $_ -MethodName GetOwner;"
    "[pscustomobject]@{name=$_.Name;pid=[int]$_.ProcessId;mb=[int]($_.WorkingSetSize/1MB);"
    "user=$(if($o.User){\"$($o.Domain)\\$($o.User)\"}else{'不明'});parent=$by[[int]$_.ParentProcessId];"
    "start=$(if($_.CreationDate){$_.CreationDate.ToString('yyyy-MM-dd HH:mm')}else{''})}}|ConvertTo-Json -Compress")


def top_procs():
    """吃記憶體最多的行程(工作集):名稱 / pid / MB / 誰開的(擁有者、父行程)/ 起始時間、開了多久。查不到回 None。"""
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command',
                            '[Console]::OutputEncoding=[Text.Encoding]::UTF8;' + PS_TOP],
                           capture_output=True, encoding='utf-8', errors='replace', timeout=120)
        rows = json.loads(r.stdout.strip() or 'null')
    except Exception:
        return None
    if isinstance(rows, dict):
        rows = [rows]
    t = datetime.datetime.now()
    for x in rows or []:
        try:
            d = t - datetime.datetime.strptime(x.get('start') or '', '%Y-%m-%d %H:%M')
            x['age'] = '%d 天 %d 小時' % (d.days, d.seconds // 3600)
        except ValueError:
            x['age'] = '不明'
    return rows


def stuck_report(label, name, rounds):
    """寫【未解】回報交中樞(DC\\5_產出\\重活卡三輪\\),回檔案路徑。"""
    d = os.path.join(DB.DC, '5_產出', '重活卡三輪')
    os.makedirs(d, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%dT%H%M%S')
    safe = ''.join(c if c not in '\\/:*?"<>|' else '_' for c in name)[:60]
    fp = os.path.join(d, '%s_%s.md' % (safe, stamp))
    procs = top_procs()
    L = ['# 【未解】重活「%s」連續 %d 輪記憶體不足沒開跑' % (name, len(rounds)), '',
         '> 依 `_協定.md` 五 A-4 第 6 條(往來 025 第三項)自動產出,交中樞。寫於 %s。' % DB.now(),
         '> 這一件**沒有做**,不得當成做完;本輪照第 6 條 ③ 接佇列的下一件。', '',
         '## 那幾輪量到的數字', '', '| 輪 | 時間 | 可用 MB | 門檻 MB |', '|---|---|---|---|']
    for i, r in enumerate(rounds, 1):
        L.append('| %d | %s | %s | %s |' % (i, r.get('t'), '量不到' if r.get('mb') is None else r['mb'], r.get('min')))
    L += ['', '## 根因:吃記憶體最多的行程(本輪當下,工作集)', '']
    if procs is None:
        L.append('查不到(PowerShell Win32_Process 讀取失敗);不猜數字。')
    else:
        L += ['| 行程 | pid | MB | 誰開的(擁有者)| 父行程 | 起始 | 開了多久 |', '|---|---|---|---|---|---|---|']
        for x in procs:
            L.append('| %s | %s | %s | %s | %s | %s | %s |' % (x.get('name'), x.get('pid'), x.get('mb'), x.get('user'),
                                                             x.get('parent') or '不明', x.get('start') or '不明', x.get('age')))
    L += ['', '執行端不得關閉不是它開的行程(往來 025「不得」);門檻不得再往下調。要中樞裁。', '']
    open(fp, 'w', encoding='utf-8', newline='\n').write('\n'.join(L))
    return fp


def fmt_secs(s):
    s = int(s)
    return '%d 分 %02d 秒' % (s // 60, s % 60)


# ---------- 主流程 ----------

def run(kind, name, cmd):
    if kind not in KINDS:
        print('類「%s」不在重活封閉清單(1 / 2 / 3 / 4);要加先回報中樞' % kind, flush=True)
        return 2
    label = '重活 %s(類 %s %s)' % (name.replace('|', '/'), kind, KINDS[kind])
    cur0 = DB.read_current()
    back_to = (cur0 or {}).get('item') or DB.read_heart().get('現在在做') or '無'

    # 規則 1:一次一件,拿不到就排隊
    fh = try_lock()
    if fh is None:
        first = holder()
        DB.log_line('| %s | 重活排隊 | %s | 前一件還在跑:%s;排到它結束,不並行 |' % (DB.now(), label, first))
        print('重活排隊:前一件 %s' % first, flush=True)
        t_q, nxt = time.time(), time.time() + DB.BEAT_SEC
        while fh is None:
            time.sleep(WAIT_POLL)
            fh = try_lock()
            if fh is None and time.time() >= nxt:
                set_doing('%s 排隊中(等 %s,已等 %s)' % (label, holder(), fmt_secs(time.time() - t_q)))
                nxt += DB.BEAT_SEC

    # 規則 2(025 第一項):開始前量可用記憶體,門檻依類
    MIN_MB = min_mb(kind)
    mb = avail_mb()
    st = stuck_load()
    if mb is None or mb < MIN_MB:
        why = '記憶體未知' if mb is None else '可用 %d MB < 門檻 %d MB' % (mb, MIN_MB)
        DB.log_line('| %s | 記憶體不足,延到下一輪 | %s | %s,未開始;該輪結束 |' % (DB.now(), label, why))
        print('記憶體不足,延到下一輪:%s' % why, flush=True)
        rounds = st.get(name, []) + [{'t': DB.now(), 'mb': mb, 'min': MIN_MB}]
        if len(rounds) >= STUCK_ROUNDS:                    # 第 6 條:第 3 輪當輪就回報,接佇列下一件
            fp = stuck_report(label, name, rounds)
            DB.log_line('| %s | 重活卡三輪已回報 | %s | 連續 %d 輪記憶體不足(%s MB);【未解】回報 %s;接佇列下一件 |'
                        % (DB.now(), label, len(rounds), '、'.join(str(r['mb']) for r in rounds), fp))
            print('連續 %d 輪記憶體不足,已寫【未解】回報:%s;接佇列下一件' % (len(rounds), fp), flush=True)
            st.pop(name, None)
            stuck_save(st)
            fh.close()
            return EXIT_STUCK
        st[name] = rounds
        stuck_save(st)
        fh.close()
        return EXIT_LOWMEM
    if name in st:                                         # 開跑了 ⇒ 連續數歸 0
        st.pop(name)
        stuck_save(st)

    open(holder_path(), 'w', encoding='utf-8', newline='\n').write(
        '%s / pid %d / %s\n' % (label, os.getpid(), DB.now()))
    os.makedirs(os.path.join(DB.LOCKDIR, 'logs'), exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%dT%H%M%S')
    lp = os.path.join(DB.LOCKDIR, 'logs', 'heavy_%s.log' % stamp)
    DB.log_line('| %s | 重活開始 | %s | 開始時可用 %d MB(門檻 %d MB);輸出 %s |' % (DB.now(), label, mb, MIN_MB, lp))

    job = make_job()
    child = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    in_job = attach(job, child.pid)                       # 起來立刻入 Job;之後它開的子行程自動在 Job 裡
    state = {'n': 0, 'last': ''}

    def pump():
        with open(lp, 'wb') as out:
            for raw in child.stdout:
                out.write(raw)
                out.flush()
                try:
                    sys.stdout.buffer.write(raw)
                    sys.stdout.flush()
                except Exception:
                    pass
                try:
                    s = raw.decode('utf-8').strip()
                except UnicodeDecodeError:                 # 子命令照系統預設(繁中 Windows = cp950)輸出
                    s = raw.decode('cp950', errors='replace').strip()
                if s:
                    state['n'] += 1
                    state['last'] = s
                    m = SEG_RE.search(s)                   # A-4 第 5 條:分段重活印「第 N 段 / 共 M 段 …」
                    if m:
                        state['seg'] = m.group(0).strip()

    th = threading.Thread(target=pump, daemon=True)
    th.start()
    t0 = time.time()
    set_doing('%s 第 0 步:剛開始' % label)
    nxt = t0 + DB.BEAT_SEC
    while True:
        try:
            rc = child.wait(timeout=max(0.2, min(5.0, nxt - time.time())))
            break
        except subprocess.TimeoutExpired:
            pass
        if time.time() >= nxt and child.poll() is None:
            last = state['last'][:60].replace('|', '/')
            seg = ('%s;' % state['seg'].replace('|', '/')) if state.get('seg') else ''
            set_doing('%s 已跑 %s,%s第 %d 行輸出:%s' % (label, fmt_secs(time.time() - t0), seg, state['n'], last or '(還沒有輸出)'))
            nxt += DB.BEAT_SEC
    th.join(timeout=10)
    peak = job_peak_mb(job)
    peak_s = ('峰值 %d MB' % peak) if peak is not None else '峰值未知%s' % ('' if in_job else '(未入 Job)')
    if rc == 0:
        DB.log_line('| %s | 重活結束 | %s | exit 0,跑了 %s;%s |' % (DB.now(), label, fmt_secs(time.time() - t0), peak_s))
    else:
        # 規則 4:被砍 / 異常結束 ⇒ 不自動重開
        DB.log_line('| %s | 重活中斷 | %s | exit %d,跑了 %s;%s;不自動重開(018 A-4 規則 4),下一輪由門鈴重新派 |'
                    % (DB.now(), label, rc, fmt_secs(time.time() - t0), peak_s))
    set_doing('%s(%s)→ 回到:%s' % (label, '結束' if rc == 0 else '中斷 exit %d' % rc, back_to))
    if cur0 is not None:                                   # CURRENT 的項目還原
        cur = DB.read_current()
        if cur is not None:
            cur.update(item=back_to)
            DB.write_current(cur)
    fh.close()
    return rc


def main(argv):
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if argv and argv[0] == 'mem':
        mb = avail_mb()
        k = argv[1] if len(argv) > 1 else '1'
        print('可用 %s MB / 門檻 %d MB(類 %s)' % ('未知' if mb is None else mb, min_mb(k), k))
        return 0
    if len(argv) >= 5 and argv[0] == 'run' and '--' in argv:
        k = argv.index('--')
        if k == 3 and argv[k + 1:]:
            return run(argv[1], argv[2], argv[k + 1:])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

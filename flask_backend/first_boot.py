# -*- coding: utf-8 -*-
"""first_boot.py —— 【第一次上線】那一支(規格 `M1_IE\\10_SPEC` `53-9` · `C-1304`)。

★`53-9` ★逐字:「雙擊一次 = 備份資料庫 → 停 5140 → 換程式 → 啟動 5140 → 檢查回應 →
  視窗最後一行只寫『成功』或『失敗,已退回原版』。」
★★執行端★不得自己重開或換 5140(第八則【禁】)⇒ ★★這一支★由 **Jim** 在機器 B 上★雙擊;
  ★執行端★只在★**開發站**(5150)上★演練它(★`--mode serve` ＋ 開發站那幾個路徑)。

★另外加一步 **②a 升級庫**(`53-4a`):★不升級的話【新程式配舊庫】——
  ★常駐站那條路(`station.py`)帶 `SKIP_SCHEMA_GUARD=1` ⇒ ★★守門不會攔,★站起得來而頁面會出錯。

★用法(★正式那一邊 = 不帶參數):
    python first_boot.py
★用法(★開發站演練):
    python first_boot.py --mode serve --port 5150 --tree <開發站根> --db <開發站的庫> --pack <包>
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import update_common as uc

HERE = os.path.dirname(os.path.abspath(__file__))
PACK_RE = re.compile(r'^第(\d+)批(?:_(.*))?$')


LOG = []
# 規格書修正單_20261009_更新取包的共享認證 條 11:失敗要分得出是【連不到/認證被拒】還是【更新包壞了/健檢沒過】
FAIL = {}


def fail(code, reason):
    FAIL['code'] = code
    FAIL['reason'] = reason


def _denied(ex):
    w = getattr(ex, 'winerror', None)
    return isinstance(ex, PermissionError) or w in (5, 1326, 1219, 1327, 1909, 1331, 2220)


def say(msg):
    LOG.append(str(msg))
    # ★更新行程是獨立起的(沒有主控台,stdout 可能是 None),所以自己把每一行落檔,不靠呼叫者接管輸出
    try:
        with io.open(os.path.join(HERE, 'data', 'update_run.log'), 'a', encoding='utf-8') as _f:
            _f.write('%s %s\n' % (time.strftime('%H:%M:%S'), msg))
    except Exception:
        pass
    try:
        print(msg)
    except UnicodeEncodeError:            # ★ME129 主控台是 cp950(★同 `release_gate._emit`)
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        sys.stdout.write(msg.encode(enc, 'replace').decode(enc, 'replace') + '\n')
    except Exception:
        pass
    try:
        sys.stdout.flush()
    except Exception:
        pass


def listening(port):
    s = socket.socket()
    s.settimeout(0.8)
    r = s.connect_ex(('127.0.0.1', int(port)))
    s.close()
    return r == 0


def listen_pid(port):
    r = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True,
                       errors='replace', creationflags=0x08000000)   # CREATE_NO_WINDOW
    for l in r.stdout.splitlines():
        m = re.search(r':%s\s+\S+\s+LISTENING\s+(\d+)' % port, l)
        if m:
            return int(m.group(1))
    return None


def _ro(p):
    return sqlite3.connect('file:' + p.replace('\\', '/') + '?mode=ro', uri=True)


def dump_sha(p):
    c = _ro(p)
    h = hashlib.sha256()
    for l in c.iterdump():
        h.update(l.encode('utf-8'))
    c.close()
    return h.hexdigest()


def newest_pack(packdir):
    best = (None, None)
    if not os.path.isdir(packdir):
        return best
    for e in os.scandir(packdir):
        if e.is_dir():
            m = PACK_RE.match(e.name)
            if m and (best[0] is None or int(m.group(1)) > best[0]):
                best = (int(m.group(1)), e.path)
    return best


def backup(db, outdir, tag):
    """①備份;★判準 = ★還原出來的與備份前相同(★不是「跑完沒報錯」—— `07_GAP` `G-61`)。"""
    os.makedirs(outdir, exist_ok=True)
    dest = os.path.join(outdir, 'first_boot_%s_%s.db'
                        % (tag, datetime.now().strftime('%Y%m%d_%H%M%S')))
    src = _ro(db)
    dst = sqlite3.connect(dest)
    src.backup(dst)
    live = hashlib.sha256()
    for l in src.iterdump():
        live.update(l.encode('utf-8'))
    dst.close()
    src.close()
    c = sqlite3.connect(dest)
    c.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    c.execute('PRAGMA journal_mode=DELETE')
    c.close()
    for sfx in ('-wal', '-shm'):
        if os.path.exists(dest + sfx):
            os.remove(dest + sfx)
    chk = os.path.join(outdir, '_restore_check')
    shutil.rmtree(chk, ignore_errors=True)
    os.makedirs(chk, exist_ok=True)
    tmp = os.path.join(chk, 'restored.db')
    b = _ro(dest)
    t = sqlite3.connect(tmp)
    b.backup(t)
    t.close()
    b.close()
    back = dump_sha(tmp)
    shutil.rmtree(chk, ignore_errors=True)
    # ★2026-10-07(Jim 裁):更新前那份備份,除了本機也存一份到共享資料夾(共享連不上 ⇒ 本機那份照用、寫系統記錄、不中斷更新)
    try:
        sys.path.insert(0, HERE)
        import share_backup as _sb
        say('  ' + _sb.copy_update(dest, tag))
    except Exception as e:
        say('  共享備份沒做(%s: %s),本機那份照常保留' % (type(e).__name__, e))
    return dest, live.hexdigest(), back


def swap(pack, tree, rbdir, cancel=None):
    base = os.path.join(pack, 'program')
    files = []
    for dp, dn, fn in os.walk(base):
        dn[:] = [d for d in dn if d != '__pycache__']
        files += [os.path.relpath(os.path.join(dp, f), base) for f in fn]
    assert files, '包裡 program\\ 一個檔都沒有'
    os.makedirs(rbdir, exist_ok=True)
    added = []
    _ap = os.path.join(rbdir, '_added.txt')
    for rel in files:
        if cancel is not None and cancel.is_set():
            raise RuntimeError('換程式被取消(逾時)')
        tgt = os.path.join(tree, rel)
        if os.path.exists(tgt):
            keep = os.path.join(rbdir, rel)
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            shutil.copy2(tgt, keep)
        else:
            added.append(rel)
            # ★新增的檔先記下來再複製:換到一半死了,開機收尾也知道哪些要刪
            io.open(_ap, 'w', encoding='utf-8').write('\n'.join(added))
        os.makedirs(os.path.dirname(tgt), exist_ok=True)
        shutil.copy2(os.path.join(base, rel), tgt)
    io.open(os.path.join(rbdir, '_added.txt'), 'w', encoding='utf-8').write('\n'.join(added))
    return files, added


unswap = uc.unswap


def _kill_watchdog(tree):
    """129 上線包的看門狗:pid 寫在 flask_backend\\watchdog.lock。先停它,否則它會在 30 秒內把剛停掉的服務又拉起來(新舊碼打架)。
    ＝ 更新期間的【看門狗維護模式】:停它 → 換版 → 由 boot.py 重起它(startup 即復原),維護時間上限 = 更新總逾時。"""
    lock = os.path.join(tree, 'flask_backend', 'watchdog.lock')
    try:
        pid = int(io.open(lock, encoding='utf-8').read().strip())
    except Exception:
        return
    # ★不加 /T(見 kill_pid)
    kill_pid(pid)
    for _ in range(20):
        try:
            os.remove(lock)
            break
        except OSError:
            time.sleep(0.5)


def watchdog_alive(tree):
    lock = os.path.join(tree, 'flask_backend', 'watchdog.lock')
    try:
        return uc.pid_alive(int(io.open(lock, encoding='utf-8').read().strip()))
    except Exception:
        return False


def station_watch_pids():
    """5140 測試站的看門狗(station_watch.py,pythonw 起)現在的 pid 清單;查不到 ⇒ []。"""
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command',
                            "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | "
                            "Where-Object { $_.CommandLine -like '*station_watch.py*' } | ForEach-Object { $_.ProcessId }"],
                           capture_output=True, timeout=60, creationflags=0x08000000)
        return [int(x) for x in (r.stdout or b'').decode('ascii', 'replace').split() if x.isdigit()]
    except Exception:
        return []


def kill_pid(pid):
    """★只殺這一個行程,【絕不加 /T】。
    加了 /T 會把它底下整棵樹殺光;2026-10-09 11:10 的 5140 事故就是這樣 —— 更新行程當時是服務的子行程,
    停站那一刀把更新行程自己一起殺了。現在更新行程也改成獨立起(update_key.apply),雙重保險。"""
    r = subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True, creationflags=0x08000000)
    if r.returncode != 0:
        out = (r.stdout or b'') + (r.stderr or b'')
        txt = out.decode('cp950', 'replace') + out.decode('utf-8', 'replace')
        if 'Access is denied' in txt or '存取被拒' in txt or '拒絕存取' in txt:
            # 2-18 條 15:停服務被作業系統擋下 ⇒ 丟出權限錯誤,由呼叫者停在這一步、回滾(不重試、不提權)
            raise PermissionError(5, '結束行程被拒(taskkill):%s' % txt.strip()[:160], 'pid %s' % pid)


def stop_station(mode, tree, port):
    """停服務:只殺【在聽埠的那個 pid】,不加 /T,不呼叫 station.py stop(它舊版有 /T)。"""
    if mode == 'service':
        _kill_watchdog(tree)
    pid = listen_pid(port)
    if pid and pid != os.getpid():
        kill_pid(pid)
    if mode == 'station':
        try:                                        # 站的 pid 檔:服務沒了它就是過期的,清掉(station.py start 會重寫)
            os.remove(os.path.join(os.path.dirname(os.environ.get('ATLAS_DB') or ''), 'station.pid'))
        except Exception:
            pass
    for _ in range(30):
        if not listening(port):
            return True
        time.sleep(1)
    return False


def start_station(mode, tree, port, db):
    if mode == 'station':
        subprocess.run([sys.executable, 'station.py', 'start'], cwd=tree,
                       capture_output=True, timeout=300, creationflags=0x08000000)
        return
    be = os.path.join(tree, 'flask_backend')
    env = dict(os.environ, ATLAS_PORT=str(port), ATLAS_DB=db, PYTHONIOENCODING='utf-8')
    if mode == 'service':
        # 2-24 條 11~12:129 的服務由看門狗起。先解除維護模式(否則看門狗看到旗標不會起服務);
        #   看門狗若還活著(例如排程在換版期間把它起回來、被維護旗標擋著)⇒ 交給它把服務拉起來,不再多起一隻(兩隻看門狗會打架)。
        uc.maint_exit()
        if watchdog_alive(tree):
            return None
    log = io.open(os.path.join(be, 'data', 'station_boot.log'), 'ab')
    if mode == 'service':
        # 129:起的是【看門狗】(它會起服務並一直守著);跟開機排程跑的是同一支 boot.py,所以更新後的狀態 = 重開機後的狀態
        return subprocess.Popen([sys.executable, '-u', os.path.join(be, 'boot.py'), 'run'], cwd=be, env=env, stdout=log,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                creationflags=0x00000008 | 0x08000000)
    return subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=be, env=env, stdout=log,
                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                            creationflags=0x00000008 | 0x08000000)


def health(port):
    """打 /api/health(免登入)。回 dict 或 None。"""
    try:
        with urllib.request.urlopen('http://127.0.0.1:%s/api/health' % port, timeout=20) as r:
            if r.status == 200:
                return json.loads(r.read().decode('utf-8', 'replace'))
    except Exception:
        pass
    return None


def wait_up(port, need=3, budget=120):
    ok = 0
    t0 = time.time()
    while time.time() - t0 < budget:
        try:
            with urllib.request.urlopen('http://127.0.0.1:%s/login' % port, timeout=20) as r:
                ok = ok + 1 if r.status == 200 else 0
                if ok >= need:
                    return True
        except Exception:
            ok = 0
        time.sleep(1.5)
    return False


def row_counts(db):
    """每張表的列數(更新前後比對用)。不碰任何內容,只數列。"""
    c = sqlite3.connect(db, timeout=30)
    try:
        out = {}
        for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall():
            out[t] = c.execute('select count(*) from "%s"' % t).fetchone()[0]
        return out
    finally:
        c.close()


def diff_counts(before, after, ignore):
    """回 [(表, 前, 後)]:更新前就有的表,列數不同者(略過 ignore)。"""
    return [(t, n, after.get(t)) for t, n in before.items() if t not in ignore and after.get(t) != n]


class NoSpace(Exception):
    def __init__(self, need_mb, free_mb):
        Exception.__init__(self, '空間不足,需要 %d MB,可用 %d MB' % (need_mb, free_mb))
        self.need_mb, self.free_mb = need_mb, free_mb


class HashMismatch(Exception):
    def __init__(self, rel, why):
        Exception.__init__(self, '%s:%s' % (rel, why))
        self.rel = rel


def _sha_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def _free_mb(path):
    p = os.path.abspath(path)
    while p and not os.path.exists(p):
        up = os.path.dirname(p)
        if up == p:
            break
        p = up
    # 可用空間是整個磁碟的事:查磁碟根(對暫存目錄本身查,目錄被拒寫時連查都被拒,錯誤還不帶檔名 —— 2026-10-20 沙盒實得)
    root = os.path.splitdrive(p)[0]
    try:
        return int(shutil.disk_usage((root + os.sep) if root else p).free // (1 << 20))
    except OSError:
        return int(shutil.disk_usage(p).free // (1 << 20))


def stage_pack(pack, stage, reserve_mb, cancel=None):
    """規格 20261009取包與安裝一律先複製到本機:清舊暫存 → 先算空間(不夠複製前就停)→ 逐檔複製 →
    逐檔雜湊(來源 / 本機副本 / 包內容.json 記載三者相同)。回檔數。失敗不刪暫存(留著供查)。"""
    shutil.rmtree(stage, ignore_errors=True)                     # 下次取包前先清掉舊的(條 6)
    files, total = [], 0
    for dp, dn, fn in os.walk(pack):
        for f in fn:
            p = os.path.join(dp, f)
            files.append(os.path.relpath(p, pack))
            total += os.path.getsize(p)
    need_mb = int(total // (1 << 20)) + 1 + int(reserve_mb)
    free_mb = _free_mb(stage)
    if free_mb < need_mb:
        raise NoSpace(need_mb, free_mb)
    declared = {}
    mf = os.path.join(pack, '包內容.json')
    if os.path.isfile(mf):
        try:
            declared = (json.load(io.open(mf, encoding='utf-8-sig')).get('files') or {})
        except Exception:
            declared = {}
    os.makedirs(stage, exist_ok=True)
    for rel in sorted(files):
        if cancel is not None and cancel.is_set():
            raise RuntimeError('下載更新檔被取消(逾時)')
        src, dst = os.path.join(pack, rel), os.path.join(stage, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            shutil.copyfile(src, dst)
        except OSError as e:
            # 2-18 條 15:Windows 的 CopyFile2 被拒時不帶檔名,分不出是「讀共享被拒」還是「寫本機暫存被拒」。
            #   就地試寫一次暫存那一層:寫不進去 ⇒ 是本機權限(帶上本機檔名丟出);寫得進去 ⇒ 照原樣丟(共享那一側)。
            if uc.local_denied(e) and uc._probe_write(os.path.dirname(dst)) is not None:
                raise PermissionError(getattr(e, 'errno', None) or 13, '寫本機暫存被拒(原始 winerror=%s %s)'
                                      % (getattr(e, 'winerror', None), getattr(e, 'strerror', None) or e), dst)
            raise
        hs, hd = _sha_file(src), _sha_file(dst)
        if hs != hd:
            raise HashMismatch(rel, '本機副本與來源不同')
        key = rel.replace('\\', '/')
        if key.startswith('program/'):
            want = declared.get(key[len('program/'):])
            if declared and want is not None and want != hs:
                raise HashMismatch(rel, '與包內容.json 記載不同')
    n_dst = sum(len(f) for _d, _s, f in os.walk(stage))
    if n_dst != len(files):
        raise IOError('取包後檔數不符 %d/%d' % (len(files), n_dst))
    return n_dst


class StepTimeout(Exception):
    def __init__(self, name, budget):
        Exception.__init__(self, '%s 超過 %d 秒' % (uc.STEP_LABEL.get(name, name), budget))
        self.step = name
        self.budget = budget


CANCEL = threading.Event()
T0 = time.time()
CTX = {}


def progress(step, **kw):
    """更新結果檔(running 狀態):更新行程 pid + 目前步驟 + 該步時限 —— 畫面讀它顯示「現在做到哪」,
    status() 用 pid 判「running 但行程已不在」。"""
    st = uc.settings()
    cur = uc.read_json(uc.RESULT) or {}
    cur.update({'running': True, 'pid': os.getpid(), 'step': step, 'step_label': uc.STEP_LABEL.get(step, step),
                'step_at': time.time(), 'step_budget_s': st['steps_s'].get(step), 'total_s': st['total_s'],
                'ts': cur.get('ts') or T0})
    cur.update(kw)
    try:
        uc.write_json(uc.RESULT, cur)
    except Exception:
        pass
    m = uc.read_json(uc.MARKER)
    if m is not None and step in ('stop', 'swap', 'migrate', 'start', 'health', 'verify'):
        m['phase'] = step
        try:
            uc.write_json(uc.MARKER, m)
        except Exception:
            pass


# 這幾步【不得從中間砍斷】:逾時只在步驟結束的邊界判(依據 00_現行有效條文總表 逾時列:「只在步驟邊界生效,不得砍斷進行中的資料庫遷移」)。
# 升級庫是一連串資料庫交易,砍在半路會留下只做一半的結構/資料;所以讓它自己跑完(或自己失敗),跑完才看有沒有超過時限。
BOUNDARY_ONLY = {'migrate'}


def run_step(name, fn, *a, use_total=True):
    """跑一步,有時限:每步逾時 + 總逾時都從 update_settings.json 來。逾時 ⇒ 丟 StepTimeout(呼叫者走失敗/回滾)。
    BOUNDARY_ONLY 的步驟不在中途砍:fn 自己跑完,回來後若已超過時限才丟 StepTimeout。"""
    progress(name)
    _t_step = time.time()
    st = uc.settings()
    budget = st['steps_s'].get(name, 120)
    if use_total:
        left = st['total_s'] - (time.time() - T0)
        if left <= 0:
            raise StepTimeout('total', st['total_s'])
        budget = min(budget, left)
    box = {}

    def work():
        try:
            box['r'] = fn(*a)
        except BaseException as e:               # noqa
            box['e'] = e
    t = threading.Thread(target=work, daemon=True)
    t.start()
    if name in BOUNDARY_ONLY:
        t.join()                                  # 不設時限地等它自己結束(它自己的失敗照常走 box['e'])
        CTX.setdefault('dur', {})[name] = round(time.time() - _t_step, 1)
        if 'e' not in box and time.time() - _t_step > budget:
            say('「%s」跑完了但超過時限 %d 秒(沒有被中途砍斷),依規則在步驟邊界判逾時' % (uc.STEP_LABEL.get(name, name), int(budget)))
            raise StepTimeout(name, int(budget))
        if 'e' in box:
            raise box['e']
        return box.get('r')
    t.join(budget)
    if t.is_alive():
        CANCEL.set()
        t.join(15)
        raise StepTimeout(name, int(budget))
    CTX.setdefault('dur', {})[name] = round(time.time() - _t_step, 1)       # 每步實際耗時:校準逾時設定用(初值 = 實測 x5)
    if 'e' in box:
        raise box['e']
    return box.get('r')


def _rollback(a, bk, rbdir, child, phase):
    """回滾(失敗/逾時/例外共用):殺壞站 → 程式退回 → 庫(動過才)還原 → 起站 → 驗證服務真的回來了。
    回 True = 回滾完成且服務可用;False = 回滾失敗(畫面要說「請找 Jim」)。
    ★更新流程自己負責把服務起回來,不依賴看門狗(5140 沒有看門狗;129 也不把復原責任丟給它)。"""
    CANCEL.clear()
    progress('rollback')
    try:
        def go():
            if child is not None:
                kill_pid(child.pid)
            stop_station(a.mode, a.tree, a.port)
            uc.restore_state(a.tree, rbdir, a.db, bk, phase, say)
            uc._prev_batch_restore(CTX.get('marker') or {})
            uc.standby_stop(a.port)
            start_station(a.mode, a.tree, a.port, a.db)
            h = wait_up(a.port)
            uc.maint_exit()                                   # 2-24 條 11:換版結束(回滾也是)⇒ 解除維護模式
            if h and a.mode == 'service':
                for _ in range(40):
                    if watchdog_alive(a.tree):
                        break
                    time.sleep(1)
            if not (h and listening(a.port)):
                return False
            # 2-24 條 3 / 驗收 (f):回滾成功 = 服務回到可用,且批次是舊批次、資料筆數與更新前相同(不只看埠與登入頁)
            mk = CTX.get('marker') or {}
            prev = mk.get('prev_batch')
            hh = health(a.port) or {}
            if not hh.get('ok'):
                say('回滾後健康頁沒過:%s' % hh)
                return False
            if prev is not None and hh.get('batch') != prev:
                say('回滾後批次 %s,不是更新前的第 %s 批' % (hh.get('batch'), prev))
                return False
            before = CTX.get('before')
            if before is not None:
                bad = diff_counts(before, row_counts(a.db), set(uc.settings()['rowcount_ignore']))
                if bad:
                    say('回滾後資料筆數與更新前不同:%s' % bad[:6])
                    return False
                say('回滾後核對:批次 %s、%d 張表筆數與更新前相同' % (hh.get('batch'), len(before)))
            return True
        ok = run_step('rollback', go, use_total=False)
    except Exception as e:
        say('★回滾本身出錯:%s %s' % (type(e).__name__, e))
        ok = False
    finally:
        uc.maint_exit()
    say('⑤回滾:服務%s' % ('回來了' if ok else '★沒回來'))
    return bool(ok)


def _finish_fail(code, reason, a, bk, rbdir, child, phase):
    fail(code, reason)
    ok = _rollback(a, bk, rbdir, child, phase)
    if ok:
        # 2-18 條 15 的白話逐字:「這一步需要系統管理員權限,已回到原版本」
        FAIL['reason'] = reason + (',已回到原版本' if code == 'E-UPD-07' else ' → 已回滾,系統維持原版本')
        try:
            os.remove(uc.MARKER)                    # 回滾做完了才清標記
        except OSError:
            pass
        say('失敗,已退回原版')
    else:
        FAIL['code'] = 'E-UPD-15'
        FAIL['reason'] = reason + ' → 回滾失敗,請找 Jim'
        try:
            os.remove(uc.MARKER)                    # 回滾動作已做完(只是服務沒起來):標記留著會在下次啟動再蓋一次庫,所以清掉,改走事故紀錄
        except OSError:
            pass
        uc._incident(CTX.get('marker') or {'target': CTX.get('n')}, 'E-UPD-15', FAIL['reason'], '\n- 更新行程記錄:`flask_backend/data/update_run.log`')
        say('失敗,回滾也沒成功,請找 Jim')
        uc.standby_start(a.port, 'down')                                         # 服務起不來:留一頁三句白話的備援頁,使用者只看到這一頁
    return 1


def _main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', default='station', choices=('station', 'serve', 'service'))
    ap.add_argument('--port', default='5140')
    ap.add_argument('--tree', default=r'D:\smartpn-mp-model-wt')
    ap.add_argument('--db', default=r'D:\smartpn-station\station.db')
    ap.add_argument('--pack', default='')
    ap.add_argument('--packdir', default=HERE)
    a = ap.parse_args()
    os.environ['ATLAS_DB'] = a.db
    global T0
    T0 = time.time()
    # 更新行程是獨立起的(不繼承服務的環境變數):apply 把需要的 ATLAS_* 寫進 update_env.json,這裡讀回來
    _ej = uc.read_json(os.path.join(HERE, 'data', 'update_env.json')) or {}
    for _k, _v in _ej.items():
        os.environ.setdefault(_k, str(_v))
    prog0 = uc.read_json(uc.RESULT) or {}
    if prog0.get('running') and prog0.get('ts'):
        T0 = float(prog0['ts'])                     # 總時限從按下更新鈕那一刻算起
    progress('precheck')                            # 第一步 = 權限預檢(2-18 條 16)

    n, pack = (None, a.pack) if a.pack else newest_pack(a.packdir)
    if not pack or not os.path.isdir(pack):
        fail('E-UPD-01', '連不到更新路徑或找不到更新包')
        say('找不到更新包(看 %s)' % a.packdir)
        say('失敗,已退回原版')
        return 1
    if n is None:
        m = PACK_RE.match(os.path.basename(pack))
        n = int(m.group(1)) if m else 0
    CTX['n'] = n
    say('包:%s' % pack)
    # ⓪ 先把整包讀到本機暫存(規格 20261009_更新取包的共享認證 條 10):取包中途斷線/被拒 ⇒ 在這一步中止,
    #    此時還沒備份、沒停站、沒換任何檔 ⇒ 版本沒換、系統照原版繼續跑。之後換程式一律從本機這份讀,不再碰共享。
    stage = uc.stage_dir(a.tree)
    CTX['stage'] = stage

    # ⓪- 權限預檢(2-18 條 16):更新鍵按下去的第一步。暫存目錄、程式樹試寫,服務控制試查;任何一項不過 ⇒ 不開始更新,系統維持原狀。
    progress('precheck')
    _pids = [listen_pid(a.port)]
    if a.mode == 'service':
        try:
            _pids.append(int(io.open(os.path.join(a.tree, 'flask_backend', 'watchdog.lock'), encoding='utf-8').read().strip()))
        except Exception:
            pass
    _bad = uc.perm_precheck(stage, a.tree, [p for p in _pids if p and p != os.getpid()])
    if _bad:
        fail('E-UPD-06', '需要系統管理員權限才能更新')
        for _what, _where, _ex in _bad:
            say('權限預檢不過:%s(%s);作業系統回:%s;執行身分:%s' % (_what, _where, uc.os_error_text(_ex), uc.identity()))
        say('需要系統管理員權限才能更新,系統維持原狀')
        return 1
    say('⓪-權限預檢:暫存目錄、程式樹、服務控制都過(執行身分 %s)' % uc.identity())

    def do_stage():
        return stage_pack(pack, stage, uc.settings()['tmp_reserve_mb'], CANCEL)
    try:
        n_dst = run_step('stage', do_stage)
    except Exception as e:
        # ★失敗保留暫存供查(規格 條 6);下次取包前才會清舊的。保留在哪,寫進日誌
        if isinstance(e, StepTimeout):
            fail('E-UPD-30', '下載更新檔逾時(%s),版本沒換' % e)
        elif isinstance(e, NoSpace):
            fail('E-UPD-04', '空間不足,需要 %d MB(本機暫存 %s 只剩 %d MB),版本沒換' % (e.need_mb, stage, e.free_mb))
        elif isinstance(e, HashMismatch):
            fail('E-UPD-05', '更新檔雜湊不符(%s),未執行,版本沒換' % e.rel)
        elif uc.local_denied(e) and str(getattr(e, 'filename', '') or '').lower().startswith(os.path.abspath(stage).lower()):
            # 2-18 條 15:寫本機暫存被作業系統 / 安全軟體擋下(不是共享認證)⇒ 停在這一步、不重試;此時還沒動任何東西
            fail('E-UPD-07', '這一步需要系統管理員權限,已回到原版本(停在:下載更新檔)')
            say('權限不足:下載更新檔;作業系統回:%s;執行身分:%s' % (uc.os_error_text(e), uc.identity()))
        elif _denied(e):
            fail('E-UPD-02', '更新路徑認證被拒,版本沒換')
        else:
            fail('E-UPD-03', '下載更新檔中途中斷,版本沒換')
        say('下載更新檔失敗(%s):%s %s' % (FAIL['code'], type(e).__name__, e))
        if os.path.isdir(stage):
            say('暫存保留在 %s(供查;下次更新前會清掉)' % stage)
        say('失敗,版本沒換')
        return 1
    prog = os.path.join(stage, 'program')
    if not os.path.isdir(prog) or not any(f for _d, _s, f in os.walk(prog)):
        fail('E-UPD-11', '更新包壞了(裡面沒有程式),版本沒換')
        say('更新包裡 program 資料夾一個檔都沒有')
        say('失敗,版本沒換')
        return 1
    pack = stage
    say('⓪下載更新檔到本機:%d 檔,逐檔雜湊與來源相同(暫存 %s)' % (n_dst, stage))

    # ⓪b 倒數(規格:更新前先倒數「系統將在 N 分鐘後更新,請先存檔」):在【備份之前】,備份才會是停站前最新的一份。
    #    倒數期間服務照常運作,/api/update/notice 讓每個開著的畫面頂端顯示倒數;倒數不計入總逾時。
    _st = uc.settings()
    _cd = int(_st['countdown_s'])
    if _cd > 0:
        _start_at = time.time() + _cd
        uc.write_json(uc.NOTICE, {'start_at': _start_at, 'est_minutes': _st['est_minutes'], 'target': n})
        progress('countdown', start_at=_start_at)
        say('⓪b倒數 %d 秒(畫面顯示「請先存檔」)' % _cd)
        while time.time() < _start_at:
            time.sleep(0.5)
        T0 += _cd
    uc.write_json(uc.NOTICE, {'start_at': time.time(), 'est_minutes': _st['est_minutes'], 'target': n})

    bkdir = os.path.join(a.tree, 'flask_backend', 'data', 'auto_backup')
    rbdir = os.path.join(a.tree, 'flask_backend', 'data',
                         'first_boot_rollback_%s' % datetime.now().strftime('%Y%m%d_%H%M%S'))
    # ① 備份
    try:
        bk, live, back = run_step('backup', backup, a.db, bkdir, '第%d批' % n)
    except Exception as e:
        fail('E-UPD-30' if isinstance(e, StepTimeout) else 'E-UPD-10',
             ('備份逾時(%s),版本沒換' % e) if isinstance(e, StepTimeout) else '更新前備份失敗,版本沒換')
        say('備份失敗:%s %s' % (type(e).__name__, e))
        say('失敗,已退回原版')
        return 1
    say('①備份:%s(還原出來比對 %s)' % (os.path.basename(bk), '相同' if live == back else '★不同'))
    if live != back:
        fail('E-UPD-10', '更新前備份驗不過,版本沒換')
        say('失敗,已退回原版')
        return 1
    prev = None
    try:
        prev = (uc.read_json(uc.STATE) or {}).get('batch')
    except Exception:
        pass
    # ★未完成標記:換程式【之前】就寫(停站會讓服務消失,更新行程若在這之後死掉,只有這個標記能讓下次啟動知道要收尾)。
    #   清它的時機只有兩個:更新成功、或回滾做完。
    marker = {'pid': os.getpid(), 'ts': time.time(), 'target': n, 'prev_batch': prev, 'phase': 'stop',
              'tree': a.tree, 'rbdir': rbdir, 'db': a.db, 'backup': bk, 'mode': a.mode, 'port': str(a.port)}
    uc.write_json(uc.MARKER, marker)
    CTX['marker'] = marker
    child = None
    phase = 'stop'
    try:
        # ② 停站(只殺站的 pid,不加 /T)
        phase = 'stop'
        # 2-24 條 11、13:換版開始前通知看門狗進入維護模式(暫停重啟);最長時限 = 更新總逾時,過了看門狗自己解除
        uc.maint_enter(uc.settings()['total_s'], step='stop')
        CTX['watch_before'] = station_watch_pids() if a.mode == 'station' else None
        stopped = run_step('stop', stop_station, a.mode, a.tree, a.port)
        say('②停站:%s' % ('停掉了' if stopped else '★停不掉'))
        if stopped:
            uc.standby_start(a.port, 'updating', _st['est_minutes'])          # 備援頁佔住埠:別人連進來看到「系統更新中,約 N 分鐘」
        if not stopped:
            return _finish_fail('E-UPD-17', '服務停不下來', a, bk, rbdir, child, 'stop')
        before = row_counts(a.db)                   # 服務已停:此刻的筆數 = 更新前的基準
        CTX['before'] = before
        # ③ 換程式
        phase = 'swap'
        files, added = run_step('swap', swap, pack, a.tree, rbdir, CANCEL)
        say('③換程式:%d 檔(新增 %d)' % (len(files), len(added)))
        # ③a 升級庫
        phase = 'migrate'
        env = dict(os.environ, ATLAS_DB=a.db, PYTHONIOENCODING='utf-8')

        def do_migrate():
            return subprocess.run([sys.executable, 'migrate.py'],
                                  cwd=os.path.join(a.tree, 'flask_backend'), env=env,
                                  capture_output=True,          # ★不設 timeout:不砍斷進行中的升級庫(逾時只在步驟邊界判,見 BOUNDARY_ONLY)
                                  creationflags=0x08000000).returncode
        rc = run_step('migrate', do_migrate)
        say('③a升級庫:rc=%d' % rc)
        if rc != 0:
            return _finish_fail('E-UPD-12', '升級資料庫沒過', a, bk, rbdir, child, 'migrate')
        # 先把新批次號寫進 update_state(健康頁的 batch 讀它;失敗回滾時 _prev_batch_restore 會改回去)
        uc.write_json(uc.STATE, {'batch': n, 'at': time.strftime('%Y-%m-%d %H:%M:%S')})
        # ④ 起站
        phase = 'start'
        uc.standby_stop(a.port)                                                # 備援頁讓出埠,真服務才綁得上
        child = run_step('start', start_station, a.mode, a.tree, a.port, a.db)
        say('④起站:新服務 pid=%s' % (getattr(child, 'pid', None) or 'station.py'))
        # ④a 檢查:埠在聽 + 健康頁通 + 健康頁批次 = 新批次 + 資料筆數與更新前相同
        phase = 'health'

        def do_health():
            if not wait_up(a.port, budget=uc.settings()['steps_s']['health'] - 10):
                return 'down'
            h = health(a.port)
            if not h or not h.get('ok'):
                return 'unhealthy'
            # ★版本標示由程式自己算:健康頁的 build = 服務啟動時算的程式檔指紋;更新行程用同一規則在換完的樹上再算一次,兩者要相同(=跑著的就是換進去的程式)
            import version_info as _vi
            want_fp = _vi.compute(a.tree)['fingerprint']
            if h.get('build') != want_fp:
                return 'build:%s≠%s' % (h.get('build'), want_fp)
            if not h.get('batch_verified') or h.get('batch') != n:
                return 'batch:%s(驗證%s)' % (h.get('batch'), h.get('batch_verified'))
            if a.mode == 'service':
                for _ in range(40):
                    if watchdog_alive(a.tree):
                        break
                    time.sleep(1)
                else:
                    return 'watchdog'
            return 'ok'
        hres = run_step('health', do_health)
        say('④a檢查結果:%s(埠在聽:%s)' % (hres, listening(a.port)))
        say('④起站並檢查:%s' % ('通了,批次=第%d批' % n if hres == 'ok' else '★沒通(%s)' % hres))
        if hres != 'ok':
            return _finish_fail('E-UPD-18' if hres == 'watchdog' else 'E-UPD-13', '更新後健檢沒過(%s)' % hres, a, bk, rbdir, child, 'health')
        phase = 'verify'

        def do_verify():
            return diff_counts(before, row_counts(a.db), set(uc.settings()['rowcount_ignore']))
        bad = run_step('verify', do_verify)
        if bad:
            say('資料筆數與更新前不同:%s' % bad[:6])
            return _finish_fail('E-UPD-19', '更新後資料筆數與更新前不同(%s 等 %d 張表)' % (bad[0][0], len(bad)), a, bk, rbdir, child, 'verify')
        say('④b資料筆數核對:%d 張表與更新前相同' % len(before))
        # 2-24 條 11~12:換版結束 ⇒ 解除維護模式,並確認看門狗還活著
        uc.maint_exit()
        if a.mode == 'station' and CTX.get('watch_before'):
            if not station_watch_pids():
                say('解除維護模式後,原本在跑的測試站看門狗不見了')
                return _finish_fail('E-UPD-18', '更新後看門狗沒有在跑', a, bk, rbdir, child, 'verify')
            say('④c看門狗:解除維護模式後還在(pid %s)' % station_watch_pids())
        # 成功:清標記(最後一步,在結果檔之前)
        try:
            os.remove(uc.MARKER)
        except OSError:
            pass
        say('成功')
        return 0
    except StepTimeout as e:
        return _finish_fail('E-UPD-30', '更新逾時(%s)' % e, a, bk, rbdir, child, phase)
    except Exception as e:
        if uc.local_denied(e):
            # 2-18 條 15:動到檔案或行程的步驟被作業系統 / 安全軟體擋下 ⇒ 立刻停在這一步、不重試、不提權、不繞路,回滾。
            _lab = uc.STEP_LABEL.get(phase, phase)
            say('權限不足:停在「%s」;作業系統回:%s;執行身分:%s' % (_lab, uc.os_error_text(e), uc.identity()))
            return _finish_fail('E-UPD-07', '「%s」這一步需要系統管理員權限' % _lab, a, bk, rbdir, child, phase)
        say('例外:%s %s' % (type(e).__name__, e))
        return _finish_fail('E-UPD-99', '更新中途出錯(%s)' % type(e).__name__, a, bk, rbdir, child, phase)


def _log_update(argv, ok, batch, prev):
    """更新鍵成敗記進日誌(規格 `日誌.md`:更新鍵 = 必記)。直接寫該站的庫;寫不進去不影響更新結果。"""
    try:
        dbp = argv[argv.index('--db') + 1] if '--db' in argv else ''
        if not dbp or not os.path.isfile(dbp):
            return
        c = sqlite3.connect(dbp, timeout=20)
        try:
            c.execute('INSERT INTO activity_log(category,actor,actor_role,action,target,result,detail) VALUES(?,?,?,?,?,?,?)',
                      ('update', '系統', 'system', '更新鍵:更新成功' if ok else '更新鍵:更新失敗(已退回)',
                       ('第 %s 批' % batch) if ok else ('仍是第 %s 批' % prev), '成功' if ok else '失敗', ((FAIL.get('code', '') + ' ') if not ok else '') + (LOG[-1] if LOG else '')[:190]))
            c.commit()
        finally:
            c.close()
    except Exception:
        pass


def main():
    # 包一層:把結果寫進 <tree>/flask_backend/data/update_result.json,更新鍵的畫面讀它(條 4 第 5 點)
    tree = r'D:\smartpn-mp-model-wt'
    argv = sys.argv[1:]
    if '--tree' in argv:
        tree = argv[argv.index('--tree') + 1]
    data = os.path.join(tree, 'flask_backend', 'data')
    prev = None
    try:
        prev = json.load(io.open(os.path.join(data, 'update_state.json'), encoding='utf-8')).get('batch')
    except Exception:
        pass
    rc = 1
    try:
        rc = _main()
    except SystemExit as e:
        rc = e.code or 0
    except Exception as e:
        say('例外:%s %s' % (type(e).__name__, e))
        say('失敗,已退回原版')
    finally:
        uc.maint_exit()                 # 不論怎麼結束,維護模式都不得留著(2-24 條 13;留下的也會被時限自動解除)
    try:
        batch = None
        if rc == 0:
            batch = json.load(io.open(os.path.join(data, 'update_state.json'), encoding='utf-8')).get('batch')
        os.makedirs(data, exist_ok=True)
        scope = ''
        stage_kept = None
        if rc == 0 and '--pack' in argv:
            # 成功才帶「本批要驗什麼」(取自包裡的 驗收範圍.md;沒有這個檔就空字串,不報錯)
            try:
                _sp = os.path.join(CTX.get('stage') or uc.stage_dir(tree), '驗收範圍.md')   # 先讀本機暫存那份(取包已落地),沒有才試原路徑
                _t = io.open(_sp if os.path.exists(_sp) else os.path.join(argv[argv.index('--pack') + 1], '驗收範圍.md'), encoding='utf-8-sig').read()
                _m = re.search(r'##\s*範圍[^\n]*\n+([^\n#]+)', _t)
                scope = _m.group(1).strip() if _m else ''
            except Exception:
                scope = ''
        _stg = CTX.get('stage')
        if _stg and os.path.isdir(_stg):
            if rc == 0:
                shutil.rmtree(_stg, ignore_errors=True)               # 成功 ⇒ 刪暫存(規格 條 6)
                if os.path.isdir(_stg):
                    stage_kept = _stg                                 # 刪不掉:照實記
            else:
                stage_kept = _stg                                     # 失敗 ⇒ 保留供查,位置寫進結果與日誌
                say('暫存保留在 %s(供查;下次更新前會清掉)' % _stg)
        io.open(os.path.join(data, 'update_result.json'), 'w', encoding='utf-8').write(json.dumps(
            {'running': False, 'ok': rc == 0, 'stage_kept': stage_kept, 'batch': batch, 'from': prev, 'ts': time.time(), 'scope': scope,
             'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'last_line': LOG[-1] if LOG else '', 'pid': os.getpid(),
             'elapsed_s': round(time.time() - T0, 1), 'durations': CTX.get('dur', {}),
             'code': (None if rc == 0 else FAIL.get('code', 'E-UPD-99')),
             'reason': (None if rc == 0 else FAIL.get('reason', '更新沒有完成,已退回')),
             'log': LOG[-12:]}, ensure_ascii=False))
        _log_update(argv, rc == 0, batch, prev)
        try:
            os.remove(uc.NOTICE)
        except OSError:
            pass
    except Exception:
        pass
    return rc


if __name__ == '__main__':
    sys.exit(main())


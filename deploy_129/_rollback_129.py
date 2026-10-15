# -*- coding: utf-8 -*-
"""129 還原 —— `129_CUTOVER_PLAN.md` 第三部。由 `atlas_129_rollback.bat <備份檔名>` 呼叫。

計畫明訂這支要做的四件事：
  1. 停 watchdog 與 serve
  2. 從備份還原 DB 與 `flask_backend/`
  3. 起服務 + health 200
  4. 印出還原後的 sha 與 `ie_process` 筆數

★**只給檔名，不給路徑**（計畫：「一行指令，不用臨場想」）：三個備份地自己去找。
  找到多份同名 → 用**四項驗證的第 4 項**（sha256 逐位元）確認它們是同一份；
  不一致就**停下來問人**，不自己挑一個 —— 「挑一個」在還原這一刻是最貴的猜測。

★**還原前先驗備份**（②可解壓 ③DB 可開）。拿一個壞掉的備份去覆蓋現場，
  等於把「一個壞掉的線上」換成「一個壞掉的線上 ＋ 沒有退路」。
★**還原前先把現況再備一份**（`pre_rollback_*`）：還原也是動作，動作就要有退路。
"""

import argparse
import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _backup_129 as bk                                            # noqa: E402

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    except Exception:
        pass

DEFAULT_PORT = int(os.environ.get('ATLAS_PORT') or '5000')       # 安裝目標不寫死:由安裝時寫進還原入口的 --root,或 _site_detect 偵測

_STEPS = []


def _emit(msg=''):
    try:
        print(msg)
    except Exception:
        print(str(msg).encode('utf-8', 'replace').decode('utf-8', 'replace'))


def step(name, ok, detail=''):
    _STEPS.append({'name': name, 'ok': bool(ok), 'detail': detail})
    _emit('  %s %s%s' % ('[OK]' if ok else '[X] ', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def port_alive(port, host='127.0.0.1'):
    import socket
    s = socket.socket()
    s.settimeout(1.5)
    try:
        s.connect((host, port))
        return True
    except Exception:
        return False
    finally:
        s.close()


def pids_on_port(port):
    try:
        p = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', timeout=60)
    except Exception:
        return []
    out = set()
    for ln in (p.stdout or '').splitlines():
        f = ln.split()
        if len(f) >= 5 and f[3] == 'LISTENING' and f[1].endswith(':%d' % port):
            try:
                out.add(int(f[4]))
            except ValueError:
                pass
    return sorted(out)


def stop_services(port, timeout=30):
    """★只依 PID 名單精準收（R26）：`netstat` 查出**真的在聽這個埠**的 PID 才殺。
    絕不用 `python.*serve.py` 這種 cmdline 模糊比對 —— 那會第一個殺掉別人的服務。"""
    killed = []
    for pid in pids_on_port(port):
        subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
        killed.append(pid)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not port_alive(port):
            return True, killed
        time.sleep(0.5)
    return (not port_alive(port)), killed


def find_backup(name):
    """三地找同名檔。回傳 (path, 說明) 或 (None, 為什麼)。"""
    hits = []
    for label, d in bk.file_sites():
        p = os.path.join(d, name)
        if os.path.isfile(p):
            hits.append((label, p, bk.sha256_file(p)))
    if not hits:
        return None, '三地都找不到 %s（%s）' % (
            name, '／'.join('%s:%s' % (l, d) for l, d in bk.file_sites()))
    digests = set(h[2] for h in hits)
    if len(digests) != 1:
        return None, ('★找到 %d 份同名但 sha256 **不一致** → 停下來問人，不自己挑：%s'
                      % (len(hits), '；'.join('%s=%s' % (h[0], h[2][:16]) for h in hits)))
    return hits[0][1], '在 %d 地找到且 sha256 一致（%s）' % (
        len(hits), '／'.join(h[0] for h in hits))


def db_path_of(root):
    return os.environ.get('ATLAS_DB') or os.path.join(root, 'flask_backend', 'data', 'atlas.db')


def health(port, timeout=90):
    t0 = time.time()
    last = None
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/api/health' % port, timeout=5) as f:
                return f.status, f.read().decode('utf-8', 'replace')[:300]
        except urllib.error.HTTPError as e:
            last = 'HTTP %s' % e.code
            return e.code, last
        except Exception as e:
            last = repr(e)
        time.sleep(1.5)
    return None, last


def main():
    ap = argparse.ArgumentParser(description='129 還原（129_CUTOVER_PLAN 第三部）')
    ap.add_argument('backup', help='備份檔名（只給檔名，三地自己找）')
    ap.add_argument('--root', default=None, help='安裝目標;不給 = 依 _site_detect 偵測')
    ap.add_argument('--port', type=int, default=DEFAULT_PORT)
    ap.add_argument('--db', default=None)
    ap.add_argument('--no-start', action='store_true', help='演練用：不起服務')
    a = ap.parse_args()

    if not a.root:                                                   # 安裝目標不寫死:沒給就偵測(多套 / 判不出 → 停,不臆測)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _site_detect as site
        det = site.decide(a.port)
        for ln in det['lines']:
            _emit(ln)
        if not det['ok']:
            _emit('[X] 判不出要還原哪一套安裝 → 停,什麼都沒動。請加 --root <安裝目標> 或拍給中樞。')
            return 2
        a.root = det['root']
    root = os.path.abspath(a.root)
    db = a.db or db_path_of(root)

    _emit('=' * 70)
    _emit('129 還原 —— %s' % a.backup)
    _emit('=' * 70)
    _emit('現場 repo：%s' % root)
    _emit('DB       ：%s　服務 port：%d' % (db, a.port))
    _emit('')

    # ── 0. 找備份 ＋ 還原前先驗它 ──
    src, why = find_backup(a.backup)
    if not step('0-1 三地找到備份且 sha256 一致', bool(src), why):
        return 2
    before = bk.db_counts(db) if os.path.isfile(db) else {'ie_process_rows': None}
    step('0-2 還原前現況', True, '線上 ie_process=%s' % before['ie_process_rows'])

    tmp = tempfile.mkdtemp(prefix='rb129_')
    try:
        with zipfile.ZipFile(src) as z:
            bad = z.testzip()
            if bad is not None:
                step('0-3 備份可解壓', False, 'CRC 壞於 %s' % bad)
                return 2
            z.extractall(tmp)
    except Exception as e:
        step('0-3 備份可解壓', False, repr(e))
        return 2
    step('0-3 備份可解壓', True, '解到 %s' % tmp)

    newdb = os.path.join(tmp, 'atlas.db')
    cnt = bk.db_counts(newdb)
    if not step('0-4 備份內 DB 開得起來且有 ie_process', cnt['ie_process_rows'] is not None,
                '備份內 ie_process=%s' % cnt['ie_process_rows']):
        return 2

    # ── 1. 停 watchdog 與 serve ──
    ok, killed = stop_services(a.port)
    if not step('1. 停服務（依埠上的 PID 名單精準收）', ok,
                '收掉 PID %s；埠存活=%s' % (killed or '無', port_alive(a.port))):
        return 2

    # ── 1-b. 還原也是動作 → 先把現況再備一份 ──
    guard = None
    try:
        if os.path.isfile(db):
            guard = os.path.join(os.path.dirname(db),
                                 'pre_rollback_%s.db' % datetime.now().strftime('%Y%m%d_%H%M%S'))
            shutil.copy2(db, guard)
        step('1-b 還原前先把現況另存一份（還原自己也要有退路）', True, guard or '(現場無 DB，略)')
    except Exception as e:
        step('1-b 還原前先把現況另存一份', False, repr(e))
        return 2

    # ── 2. 還原 DB 與 flask_backend/ ──
    try:
        os.makedirs(os.path.dirname(db), exist_ok=True)
        shutil.copy2(newdb, db)
        step('2-a 還原 DB', True, '%s → %s' % (os.path.basename(src), db))
    except Exception as e:
        step('2-a 還原 DB', False, repr(e))
        return 2

    src_fb = os.path.join(tmp, 'flask_backend')
    if os.path.isdir(src_fb):
        n = 0
        for dirpath, _dirnames, filenames in os.walk(src_fb):
            for fn in filenames:
                s = os.path.join(dirpath, fn)
                rel = os.path.relpath(s, tmp)
                d = os.path.join(root, rel)
                try:
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    shutil.copy2(s, d)
                    n += 1
                except OSError:
                    pass
        step('2-b 還原 flask_backend/', n > 0, '覆蓋 %d 個檔' % n)
    else:
        step('2-b 還原 flask_backend/', True, '備份內無 flask_backend/（純 DB 備份）')

    after = bk.db_counts(db)
    if not step('2-c ★還原後 ie_process 筆數 == 備份內筆數',
                after['ie_process_rows'] == cnt['ie_process_rows'],
                '備份 %s ／ 還原後 %s' % (cnt['ie_process_rows'], after['ie_process_rows'])):
        return 2

    # ── 3. 起服務 + health 200 ──
    if a.no_start:
        step('3. 起服務 + health 200', True, '（--no-start：演練跳過起服務）')
    else:
        bat = os.path.join(root, 'flask_backend', 'start.bat')
        if os.path.isfile(bat):
            subprocess.Popen(['cmd', '/c', 'start', '', '/min', bat],
                             cwd=os.path.join(root, 'flask_backend'))
        st, body = health(a.port)
        if not step('3. 起服務 + health 200', st == 200, 'health → %s %s' % (st, (body or '')[:120])):
            _emit('  ★服務沒起來，但**資料已經還原好了**。請拍照回報，不要再跑第二次。')
            return 1

    # ── 4. 印出還原後的版本與 ie_process 筆數 ──
    # ★2026-10-15 主鏈去 git 化:129 沒有 git,版本改由 /api/health 的 build 指紋判(不呼叫 git)。
    build = None
    try:
        import json as _json
        build = (_json.loads(body or '{}') or {}).get('build') if not a.no_start else None
    except Exception:                                                # noqa: BLE001
        build = None
    _emit('')
    _emit('=' * 70)
    _emit('[OK] 還原完成')
    _emit('     現場版本(build) ：%s' % (build or '(未起服務或取不到)'))
    _emit('     ie_process 筆數 ：%s（還原前 %s ／ 備份內 %s）'
          % (after['ie_process_rows'], before['ie_process_rows'], cnt['ie_process_rows']))
    _emit('     actual-header   ：%s　Σ=%r' % (after['actual_headers'], after['actual_sum']))
    if guard:
        _emit('     還原前的現況已另存：%s' % guard)
    _emit('=' * 70)
    shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())

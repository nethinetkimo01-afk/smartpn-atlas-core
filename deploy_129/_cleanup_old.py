# -*- coding: utf-8 -*-
r"""安裝完成後清除舊安裝(工單 20261015〈安裝目標路徑與開機自啟_129實戰缺陷〉第九項;
Jim 2026-10-15 13:21 逐字:「新包安裝時,把所有舊的全部刪除,不要再留錯誤的東西」)。

範圍(9-1):只清「確認不是本次安裝目標」的本系統舊安裝 —— 全部【逐名】寫在包內 install_target.json 的 cleanup 段:
  old_dirs       舊程式目錄(每項帶 install_root:該目錄底下那一套安裝的根;用它證明「這是本系統」)
  old_tasks      舊排程名(只刪「名字在清單上、且動作指向要刪的舊目錄」的那幾條)
  old_pack_dirs  舊安裝包資料夾(可含 %USERPROFILE% 等環境變數;要有本系統安裝包的標記檔才算本系統)
  old_env_names  舊環境變數名(機器層 / 使用者層;只刪「值指向要刪的舊目錄」的那幾個;PATH 只拿掉指向舊目錄的那幾段)
白名單(9-2):WL_* 常數 + 本次安裝目標 + 一鍵安裝資料夾 + 執行中的直譯器 + 三地備份目錄 + 任何網路路徑,一律不動。
  判定:要刪的路徑 == 白名單路徑、是它的上層、或在它底下 → 一律不刪(只報)。
  要刪的目錄裡只要有任何一個檔名符合備份檔樣式 → 整項不刪(只報),不得刪除任何備份。
順序(9-3):gate(安裝全綠 + 健康頁 200)→ 整包壓縮存三地 + 四項驗證 → 印將要刪除的清單 → 刪 → 複查(刪的不在、白名單仍在且雜湊不變)
  → 任一項不符 → 從那一包還原,報「清除失敗:哪一項」。
不得(9-4):不用前綴 / 通配決定刪誰(刪誰只看清單上的逐名項目;樣式比對只用在「保護備份」這一側);不確定是不是本系統 → 只報不刪。
★零第三方依賴(標準庫);只在 Windows 上跑排程 / 登錄檔的部分。
"""
import fnmatch
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import _backup_129 as bk          # noqa: E402  三地與既有備份鏈同一份(file_sites / distribute)

# ── 9-2 白名單常數(逐名;測試 test_cleanup_old 擋住:這幾項一定在、而且放進刪除清單一定被擋)──
WL_BACKUP_DIRS = (r'D:\atlas_backup', r'D:\smartpn-secrets\backup\129', r'D:\atlas_backup_129')
WL_BACKUP_FILE_PATTERNS = ('換庫前備份_*.db', '進場前庫備份_*.db', 'atlas_129_*.zip', '舊安裝清除前備份_*.zip')
# Live ME129 2026-11-30: listener/watchdog = ie5 AppData Python314.
# C:\Python314 曾於 2026-11-28 capture 出現 → 次候選，勿當唯一。
WL_INTERPRETERS = (
    r'C:\Users\ie5\AppData\Local\Programs\Python\Python314',
    r'C:\Python314',
)
BACKUP_NAME = '舊安裝清除前備份_%s.zip'
PACK_MARKERS = ('MANIFEST.json', '_pack_main.py', '_deploy_129.py', 'INSTALL_129.bat', 'install_129.py', '一鍵安裝.bat')
ENV_KEYS = {'機器層': (r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment', 'HKLM'),
            '使用者層': (r'Environment', 'HKCU')}
VOLATILE_DIRS = {'data', 'logs', 'log', '__pycache__'}          # 白名單雜湊不比執行中會變的東西(庫、紀錄、位元組碼)
VOLATILE_SUFFIX = ('.log', '-wal', '-shm', '.lock', '.pid', '.pyc')
# ★服務執行中自己會改寫的狀態檔(逐名,不用通配):watchdog.py write_status 每 30 秒一輪改寫 watchdog_status.json;
#   boot.py write_address 開機 60 秒後、之後每 6 小時改寫 連線位址.txt。
#   演練 v2r5 劇本 S2 實得:第 5b 步拍白名單指紋後,看門狗在 16:04:42 改寫 watchdog_status.json → 「本次安裝目標雜湊變了」→ 誤判清除失敗並還原。
VOLATILE_NAMES = ('watchdog_status.json', '連線位址.txt')
DRILL = os.environ.get('ATLAS_DRILL') == '1'


def norm(p):
    return os.path.normcase(os.path.normpath(os.path.expandvars(p))) if p else ''


def inside(child, parent):
    c, p = norm(child), norm(parent)
    return bool(c and p) and (c == p or c.startswith(p.rstrip('\\/') + os.sep))


def _run(cmd, timeout=120):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        out = p.stdout.decode('utf-8', 'replace') if p.stdout.startswith(b'\xef\xbb\xbf') or b'<?xml' in p.stdout[:64] \
            else p.stdout.decode('mbcs' if os.name == 'nt' else 'utf-8', 'replace')
        return p.returncode, out
    except Exception as e:                                           # noqa: BLE001
        return -1, repr(e)


# ══ 白名單 ════════════════════════════════════════════════════════════════════
def whitelist(target, here):
    """回 [(標籤, 路徑, 雜湊方式)]。雜湊方式:files = 原有每個檔仍在且 sha256 不變(備份目錄:本步驟自己放進去的清除前備份是新增,不算變動);
    stable = 整棵逐檔 sha256,略過執行中會變的(庫、紀錄、位元組碼)。"""
    wl = [('備份目錄', p, 'files') for p in WL_BACKUP_DIRS]
    for label, p in bk.file_sites():
        if norm(p) not in {norm(x[1]) for x in wl}:
            wl.append(('備份目錄(%s)' % label, p, 'files'))
    wl += [('新套直譯器', p, 'stable') for p in WL_INTERPRETERS]
    if norm(sys.base_prefix) not in {norm(x[1]) for x in wl}:
        wl.append(('執行中的直譯器', sys.base_prefix, 'stable'))
    wl.append(('本次安裝目標', target, 'stable'))
    if here:
        wl.append(('一鍵安裝資料夾', here, 'stable'))
    return wl


def forbidden(path, wl):
    """要刪的路徑撞到白名單 → 回原因;沒撞到回 None。網路路徑一律擋(共享資料夾上的任何東西都不動)。"""
    if norm(path).startswith('\\\\'):
        return '網路路徑(共享資料夾上的任何東西都不動)'
    for label, w, _ in wl:
        if inside(path, w):
            return '在白名單「%s」%s 底下' % (label, w)
        if inside(w, path):
            return '底下含白名單「%s」%s' % (label, w)
    return None


def backup_files_inside(path, limit=5):
    hit = []
    for dp, dn, fn in os.walk(path):
        for f in fn:
            if any(fnmatch.fnmatch(f, pat) for pat in WL_BACKUP_FILE_PATTERNS):
                hit.append(os.path.join(dp, f))
                if len(hit) >= limit:
                    return hit
    return hit


def _sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def fingerprint(path, mode='full'):
    """目錄 → 逐檔 (相對路徑, sha256) 排序後再雜湊(mode=files 回 {相對路徑: sha256});檔 → sha256;不存在 → None。"""
    if not os.path.exists(path):
        return None
    if os.path.isfile(path):
        return _sha(path)
    if mode == 'files':
        m = {}
        for dp, dn, fn in os.walk(path):
            for f in fn:
                q = os.path.join(dp, f)
                try:
                    m[os.path.relpath(q, path).lower()] = _sha(q)
                except OSError as e:
                    m[os.path.relpath(q, path).lower()] = 'ERR ' + e.__class__.__name__
        return m
    h = hashlib.sha256()
    for dp, dn, fn in os.walk(path):
        if mode == 'stable':
            dn[:] = [d for d in dn if d.lower() not in VOLATILE_DIRS]
        dn.sort()
        for f in sorted(fn):
            if mode == 'stable' and (f.lower().endswith(VOLATILE_SUFFIX) or f.lower() in VOLATILE_NAMES):
                continue
            p = os.path.join(dp, f)
            try:
                h.update(('%s\0%s\n' % (os.path.relpath(p, path).lower(), _sha(p))).encode('utf-8'))
            except OSError as e:
                h.update(('%s\0ERR %s\n' % (os.path.relpath(p, path).lower(), e.__class__.__name__)).encode('utf-8'))
    return h.hexdigest()


def dir_size(path):
    n = 0
    for dp, dn, fn in os.walk(path):
        for f in fn:
            try:
                n += os.path.getsize(os.path.join(dp, f))
            except OSError:
                pass
    return n


# ══ 現況讀取(可注入,測試用)═══════════════════════════════════════════════════
def list_processes():
    """[(pid, exe, cmdline)]。"""
    if os.name != 'nt':
        return []
    ps = ('Get-CimInstance Win32_Process | ForEach-Object { "{0}`t{1}`t{2}" -f $_.ProcessId, $_.ExecutablePath, $_.CommandLine }')
    rc, out = _run(['powershell', '-NoProfile', '-Command',
                    '[Console]::OutputEncoding=[Text.Encoding]::UTF8;' + ps], timeout=120)
    res = []
    for ln in out.splitlines():
        parts = ln.split('\t')
        if len(parts) >= 3 and parts[0].strip().isdigit():
            res.append((int(parts[0]), parts[1], '\t'.join(parts[2:])))
    return res


def task_xml(name):
    rc, out = _run(['schtasks', '/Query', '/TN', name, '/XML'], timeout=60)
    return out[out.index('<'):] if rc == 0 and '<' in out else None


def read_env():
    """{(層, 名): (值, 型別)};非 Windows 回空。"""
    res = {}
    if os.name != 'nt':
        return res
    import winreg
    for scope, (key, hive) in ENV_KEYS.items():
        root = winreg.HKEY_LOCAL_MACHINE if hive == 'HKLM' else winreg.HKEY_CURRENT_USER
        try:
            with winreg.OpenKey(root, key) as k:
                i = 0
                while True:
                    try:
                        n, v, t = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    res[(scope, n)] = (v, t)
                    i += 1
        except OSError:
            pass
    return res


def write_env(scope, name, value, typ):
    """value=None → 刪除。回 (ok, 詳情)。"""
    import winreg
    key, hive = ENV_KEYS[scope]
    root = winreg.HKEY_LOCAL_MACHINE if hive == 'HKLM' else winreg.HKEY_CURRENT_USER
    try:
        with winreg.OpenKey(root, key, 0, winreg.KEY_SET_VALUE) as k:
            if value is None:
                winreg.DeleteValue(k, name)
            else:
                winreg.SetValueEx(k, name, 0, typ, value)
        return True, ''
    except OSError as e:
        return False, repr(e)


# ══ 規劃:要刪什麼、只報什麼 ════════════════════════════════════════════════════
def plan(cfg, target, here, wl=None, tasks_xml=None, env=None, procs=None):
    """回 {'delete': [item], 'report': [item]}。item = {kind, label, path/name, why, size, ...}。
    tasks_xml / env / procs 可注入(測試);預設讀現場。"""
    c = (cfg or {}).get('cleanup') or {}
    wl = wl if wl is not None else whitelist(target, here)
    procs = procs if procs is not None else list_processes()
    tasks_xml = tasks_xml if tasks_xml is not None else task_xml
    env = env if env is not None else read_env()
    out = {'delete': [], 'report': []}

    def put(ok, item):
        out['delete' if ok else 'report'].append(item)

    del_dirs = []
    for d in c.get('old_dirs') or []:
        p, ir = os.path.expandvars(d.get('path') or ''), os.path.expandvars(d.get('install_root') or '')
        it = {'kind': 'dir', 'label': '舊程式目錄', 'path': os.path.normpath(p) if p else p}
        if not p or not os.path.isdir(p):
            it['why'] = '不存在(略過)'
            put(False, it)
            continue
        it['size'] = dir_size(p)
        bad = forbidden(p, wl)
        if bad:
            it['why'] = '白名單擋下:%s' % bad
        elif not (ir and inside(ir, p) and os.path.isfile(os.path.join(ir, 'flask_backend', 'serve.py'))):
            it['why'] = '不確定是不是本系統(%s 底下找不到 flask_backend\\serve.py)→ 只報不刪' % (ir or '(沒寫 install_root)')
        elif inside(target, p) or inside(ir, target):
            it['why'] = '是本次安裝目標(或含本次安裝目標)'
        else:
            bf = backup_files_inside(p)
            busy = [(pid, exe) for pid, exe, cmd in procs if (exe and inside(exe, p)) or (norm(p) + os.sep) in norm_text(cmd)]
            if bf:
                it['why'] = '裡面有備份檔(不得刪除任何備份)→ 只報不刪:%s' % '、'.join(bf)
            elif busy:
                it['why'] = '有行程正在用它(pid %s)→ 只報不刪' % '、'.join(str(x[0]) for x in busy[:5])
            else:
                it['why'] = '舊安裝:%s 底下有本系統安裝(%s),不是本次安裝目標 %s' % (p, ir, target)
                del_dirs.append(p)
                put(True, it)
                continue
        put(False, it)

    old_roots = del_dirs[:]
    for t in c.get('old_tasks') or []:
        it = {'kind': 'task', 'label': '舊排程', 'name': t}
        x = tasks_xml(t)
        if x is None:
            it['why'] = '不存在(略過)'
            put(False, it)
            continue
        act = ' '.join(re.findall(r'<(?:Command|Arguments|WorkingDirectory)>(.*?)</', x, re.S | re.I))
        act_n = norm_text(act)
        hits = [r for r in old_roots if (norm(r) + os.sep) in (act_n + os.sep)]
        it['xml'] = x
        it['action'] = act.strip()
        if norm(target) and act_n.find(norm(target)) >= 0:
            it['why'] = '動作指向本次安裝目標 → 不刪'
        elif not hits:
            it['why'] = '動作沒有指向要刪的舊目錄(%s)→ 不確定,只報不刪' % act.strip()[:120]
        else:
            it['why'] = '排程名在清單上,動作指向舊目錄 %s' % hits[0]
            put(True, it)
            continue
        put(False, it)

    for d in c.get('old_pack_dirs') or []:
        p = os.path.normpath(os.path.expandvars(d))
        it = {'kind': 'dir', 'label': '舊安裝包資料夾', 'path': p}
        if '%' in p or not os.path.isdir(p):
            it['why'] = '不存在(略過)'
            put(False, it)
            continue
        it['size'] = dir_size(p)
        bad = forbidden(p, wl)
        marks = [m for m in PACK_MARKERS if os.path.isfile(os.path.join(p, m))]
        if not marks:
            for sub in sorted(os.listdir(p)):
                marks += ['%s\\%s' % (sub, m) for m in PACK_MARKERS if os.path.isfile(os.path.join(p, sub, m))]
        bf = backup_files_inside(p)
        if bad:
            it['why'] = '白名單擋下:%s' % bad
        elif not marks:
            it['why'] = '找不到本系統安裝包的標記檔(%s)→ 不確定,只報不刪' % '、'.join(PACK_MARKERS)
        elif bf:
            it['why'] = '裡面有備份檔(不得刪除任何備份)→ 只報不刪:%s' % '、'.join(bf)
        else:
            it['why'] = '舊安裝包(有標記檔 %s),不是本次一鍵安裝資料夾' % '、'.join(marks[:3])
            put(True, it)
            continue
        put(False, it)

    names = [n.upper() for n in (c.get('old_env_names') or [])]
    for (scope, n), (v, typ) in sorted(env.items()):
        if n.upper() not in names:
            continue
        if n.upper() == 'PATH':
            segs = [s for s in str(v).split(';')]
            drop = [s for s in segs if s.strip() and any(inside(s.strip().strip('"'), r) for r in old_roots)]
            if drop:
                put(True, {'kind': 'env_path', 'label': '環境變數 PATH 指向舊目錄的段', 'scope': scope, 'name': n, 'value': v, 'type': typ,
                           'drop': drop, 'why': '%s PATH 有 %d 段指向舊目錄:%s' % (scope, len(drop), '、'.join(drop))})
            continue
        it = {'kind': 'env', 'label': '舊環境變數', 'scope': scope, 'name': n, 'value': v, 'type': typ}
        val = str(v).strip().strip('"')
        if any(inside(val, r) for r in old_roots):
            it['why'] = '%s %s = %s 指向舊目錄' % (scope, n, v)
            put(True, it)
        else:
            it['why'] = '%s %s = %s 沒有指向要刪的舊目錄 → 不動' % (scope, n, v)
            put(False, it)
    return out


def norm_text(s):
    return os.path.normcase((s or '').replace('"', '').replace('/', '\\'))


def item_key(it):
    return it.get('path') or ('%s %s' % (it.get('scope', ''), it.get('name')) if it['kind'].startswith('env') else '排程 %s' % it.get('name'))


# ══ 9-3 第 1 步:閘 ════════════════════════════════════════════════════════════
def gate_check(gate, port):
    """安裝全綠才准清:主鏈 exit 0、換庫七項逐項相同、服務在聽、健康頁 200(當場再打一次)。回 (ok, 不過的項)。"""
    bad = []
    g = gate or {}
    if g.get('chain_rc') != 0:
        bad.append('主鏈 exit=%s(不是 0)' % g.get('chain_rc'))
    if g.get('seven_ok') is not True:
        bad.append('七項內容指標沒有逐項相同')
    code = None
    try:
        code = urllib.request.urlopen('http://127.0.0.1:%d/api/health' % port, timeout=20).getcode()
    except Exception as e:                                           # noqa: BLE001
        code = repr(e)[:80]
    if code != 200:
        bad.append('健康頁不是 200(%s)' % code)
    return not bad, bad


# ══ 9-3 第 2 步:整包壓縮存三地 + 四項驗證 ════════════════════════════════════════
def build_backup(items, ts, workdir):
    zp = os.path.join(workdir, BACKUP_NAME % ts)
    inv = {'created': time.strftime('%Y-%m-%d %H:%M:%S'), 'items': []}
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for i, it in enumerate(items):
            rec = {k: v for k, v in it.items() if k not in ('xml',)}
            if it['kind'] == 'dir':
                files = []
                for dp, dn, fn in os.walk(it['path']):
                    for f in fn:
                        p = os.path.join(dp, f)
                        rel = os.path.relpath(p, it['path'])
                        z.write(p, 'dirs/%d/%s' % (i, rel.replace(os.sep, '/')))
                        files.append([rel.replace(os.sep, '/'), _sha(p)])
                    if not fn and not dn:
                        z.writestr('dirs/%d/%s/' % (i, os.path.relpath(dp, it['path']).replace(os.sep, '/')), '')
                rec['files'] = files
            elif it['kind'] == 'task':
                z.writestr('tasks/%d.xml' % i, it['xml'].encode('utf-16'))
            inv['items'].append(rec)
        z.writestr('inventory.json', json.dumps(inv, ensure_ascii=False, indent=1))
    return zp


def verify_backup(placed, n_items):
    """四項:① 三地存在非零 ② 可解壓(CRC 全過)③ 內容可讀(清單逐檔 sha256 相符、排程 XML 讀得出來)④ 三地 sha256 一致。"""
    checks = []
    live = [(l, p) for l, p, e in placed if p and os.path.isfile(p)]
    r1 = ['%s=%s' % (l, ('%d bytes' % os.path.getsize(p)) if p and os.path.isfile(p) else ('複製失敗 %s' % e)) for l, p, e in placed]
    checks.append(('①', '三地存在且非零', len(live) == 3 and all(os.path.getsize(p) > 0 for _, p in live), '；'.join(r1)))
    ok2, ok3, d2, d3 = True, True, [], []
    for l, p in live:
        tmp = tempfile.mkdtemp(prefix='clean_bk_')
        try:
            with zipfile.ZipFile(p) as z:
                bad = z.testzip()
                if bad is not None:
                    ok2 = False
                    d2.append('%s=CRC 壞於 %s' % (l, bad))
                    continue
                z.extractall(tmp)
            d2.append('%s=可解壓' % l)
            inv = json.load(io.open(os.path.join(tmp, 'inventory.json'), encoding='utf-8'))
            nbad = 0
            for i, rec in enumerate(inv['items']):
                if rec['kind'] == 'dir':
                    for rel, h in rec['files']:
                        q = os.path.join(tmp, 'dirs', str(i), *rel.split('/'))
                        if not os.path.isfile(q) or _sha(q) != h:
                            nbad += 1
                elif rec['kind'] == 'task':
                    x = open(os.path.join(tmp, 'tasks', '%d.xml' % i), 'rb').read().decode('utf-16')
                    if '<Task' not in x:
                        nbad += 1
            if len(inv['items']) != n_items or nbad:
                ok3 = False
            d3.append('%s=%d 項、不符 %d' % (l, len(inv['items']), nbad))
        except Exception as e:                                       # noqa: BLE001
            ok2 = ok3 = False
            d2.append('%s=例外 %r' % (l, e))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    checks.append(('②', '可解壓', ok2 and len(live) == 3, '；'.join(d2)))
    checks.append(('③', '內容可讀(清單逐檔 sha256 相符)', ok3 and len(live) == 3, '；'.join(d3)))
    hs = {l: _sha(p) for l, p in live}
    checks.append(('④', '三地 sha256 一致', len(hs) == 3 and len(set(hs.values())) == 1, '；'.join('%s=%s' % (l, h[:16]) for l, h in hs.items())))
    return all(c[2] for c in checks), checks


# ══ 9-3 第 4、5、6 步:刪、複查、還原 ═══════════════════════════════════════════
def _rmtree(p):
    def onerr(fn, path, exc):
        try:
            os.chmod(path, 0o666)
            fn(path)
        except Exception:                                            # noqa: BLE001
            pass
    if sys.version_info >= (3, 12):
        shutil.rmtree(p, onexc=onerr)
    else:
        shutil.rmtree(p, onerror=onerr)


def delete_item(it):
    try:
        if it['kind'] == 'dir':
            _rmtree(it['path'])
            return not os.path.exists(it['path']), '' if not os.path.exists(it['path']) else '刪完仍在'
        if it['kind'] == 'task':
            rc, out = _run(['schtasks', '/Delete', '/TN', it['name'], '/F'])
            return rc == 0, out.strip()[:200]
        if it['kind'] == 'env':
            return write_env(it['scope'], it['name'], None, it['type'])
        if it['kind'] == 'env_path':
            keep = [s for s in str(it['value']).split(';') if s not in it['drop']]
            return write_env(it['scope'], it['name'], ';'.join(keep), it['type'])
    except Exception as e:                                           # noqa: BLE001
        return False, repr(e)
    return False, '未知種類'


def gone(it, env=None):
    if it['kind'] == 'dir':
        return not os.path.exists(it['path'])
    if it['kind'] == 'task':
        return task_xml(it['name']) is None
    env = env if env is not None else read_env()
    cur = env.get((it['scope'], it['name']))
    if it['kind'] == 'env':
        return cur is None
    return cur is not None and not any(s in str(cur[0]).split(';') for s in it['drop'])


def restore(zp, items, log):
    """從備份包還原每一項。回 (全部還原成功?, 失敗項)。"""
    tmp = tempfile.mkdtemp(prefix='clean_restore_')
    fails = []
    try:
        with zipfile.ZipFile(zp) as z:
            z.extractall(tmp)
        for i, it in enumerate(items):
            ok, det = False, ''
            try:
                if it['kind'] == 'dir':
                    src = os.path.join(tmp, 'dirs', str(i))
                    if os.path.exists(it['path']):
                        shutil.copytree(src, it['path'], dirs_exist_ok=True)
                    else:
                        shutil.copytree(src, it['path'])
                    ok = os.path.isdir(it['path'])
                elif it['kind'] == 'task':
                    rc, det = _run(['schtasks', '/Create', '/TN', it['name'], '/XML', os.path.join(tmp, 'tasks', '%d.xml' % i), '/F'])
                    ok = rc == 0
                elif it['kind'] in ('env', 'env_path'):
                    ok, det = write_env(it['scope'], it['name'], it['value'], it['type'])
            except Exception as e:                                   # noqa: BLE001
                det = repr(e)
            log('    還原 %s:%s%s' % (item_key(it), '[OK]' if ok else '[X]', '' if ok else ' ' + str(det)[:160]))
            if not ok:
                fails.append(item_key(it))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return not fails, fails


def run(gate, cfg, target, here, port, log=print, ts=None, workdir=None):
    """回 {'status': refused|nothing|backup_failed|done|failed_restored|failed_unrestored, 'reason', 'deleted', 'report', 'zip'}。"""
    ts = ts or time.strftime('%Y%m%d_%H%M%S')
    res = {'status': None, 'reason': '', 'deleted': [], 'report': [], 'zip': None}
    ok, bad = gate_check(gate, port)
    log('  9-3 第 1 步 安裝全綠才清:%s' % ('[OK] 主鏈 exit 0、七項逐項相同、健康頁 200' if ok else '[X] ' + '；'.join(bad)))
    if not ok:
        res.update(status='refused', reason='安裝沒全綠,一個都不刪:' + '；'.join(bad))
        return res
    wl = whitelist(target, here)
    p = plan(cfg, target, here, wl=wl)
    res['report'] = p['report']
    for it in p['report']:
        log('  [只報不刪] %s %s —— %s' % (it['label'], item_key(it), it['why']))
    items = p['delete']
    if not items:
        res.update(status='nothing', reason='沒有要清的舊安裝')
        log('  沒有要清的舊安裝(清單上的項目都不存在,或都只報不刪)。')
        return res
    wl_before = [(l, w, m, fingerprint(w, m)) for l, w, m in wl]
    # 第 2 步:備份
    work = workdir or tempfile.mkdtemp(prefix='clean_work_')      # 不放一鍵安裝資料夾(它在白名單,雜湊要不變)
    zp = build_backup(items, ts, work)
    placed = bk.distribute(zp)
    vok, checks = verify_backup(placed, len(items))
    res['zip'] = [x[1] for x in placed]
    for n, title, okc, det in checks:
        log('  9-3 第 2 步 備份驗證%s %s:%s  %s' % (n, title, '[OK]' if okc else '[X]', det))
    if os.path.abspath(zp) not in {os.path.abspath(x[1]) for x in placed if x[1]}:
        try:
            os.remove(zp)                                            # 工作暫存(三地各有一份,這份不是備份地)
        except OSError:
            pass
    if not vok:
        res.update(status='backup_failed', reason='備份四項不全過,停手不刪')
        return res
    zp_use = next(x[1] for x in placed if x[1])
    # 第 3 步:將要刪除的清單
    log('  9-3 第 3 步 將要刪除的清單(%d 項):' % len(items))
    for it in items:
        sz = it.get('size')
        log('    - %s %s  大小 %s  ← %s' % (it['label'], item_key(it), ('%d bytes' % sz) if sz is not None else '-', it['why']))
    # 第 4 步:刪
    order = sorted(range(len(items)), key=lambda i: {'task': 0, 'env': 1, 'env_path': 1, 'dir': 2}[items[i]['kind']])
    for i in order:
        okd, det = delete_item(items[i])
        log('  9-3 第 4 步 刪 %s:%s%s' % (item_key(items[i]), '[OK]' if okd else '[X]', '' if okd else ' ' + str(det)[:160]))
    # 第 5 步:複查
    env_now = read_env()
    miss = []
    for it in items:
        g = gone(it, env_now)
        if DRILL and os.environ.get('ATLAS_CLEAN_SIM_RECHECK') and os.environ['ATLAS_CLEAN_SIM_RECHECK'] in item_key(it):
            g = False                                                # 演練 seam(9-5 紅向):偽造一項複查不符
        log('  9-3 第 5 步 複查 %s 已不存在:%s' % (item_key(it), '[OK]' if g else '[X]'))
        if not g:
            miss.append('%s 仍在' % item_key(it))
    for l, w, m, h0 in wl_before:
        h1 = fingerprint(w, m)
        if h0 is None:
            log('  9-3 第 5 步 白名單 %s %s:本來就不存在(不適用)' % (l, w))
            continue
        if m == 'files':
            lost = sorted(k for k, v in h0.items() if (h1 or {}).get(k) != v)
            okw = h1 is not None and not lost
            det = '[OK](原有 %d 檔逐檔相同)' % len(h0) if okw else '[X] %s' % ('不見了' if h1 is None else '原有檔不見或變了:%s' % '、'.join(lost[:5]))
        else:
            okw = h1 == h0
            det = '[OK]' if okw else '[X] %s → %s' % (h0[:12], (h1 or '不存在')[:12])
        log('  9-3 第 5 步 白名單 %s %s 仍在且雜湊不變:%s' % (l, w, det))
        if not okw:
            miss.append('白名單 %s %s %s' % (l, w, '不見了' if h1 is None else '雜湊變了'))
    if not miss:
        res.update(status='done', deleted=items)
        log('  [OK] 清除舊安裝完成:刪 %d 項;備份在三地 %s' % (len(items), BACKUP_NAME % ts))
        return res
    # 第 6 步:還原
    log('  9-3 第 6 步 複查不符(%s)→ 從備份包還原' % '；'.join(miss))
    rok, rfails = restore(zp_use, items, log)
    res.update(status='failed_restored' if rok else 'failed_unrestored',
               reason='清除失敗:%s%s' % ('；'.join(miss), '' if rok else '(還原也失敗:%s)' % '；'.join(rfails)))
    return res

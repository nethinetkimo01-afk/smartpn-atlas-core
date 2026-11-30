# -*- coding: utf-8 -*-
"""C-1495:安裝完成後清除舊安裝(工單 20261015 第九項;Jim 2026-10-15 13:21 裁定)。

  W  白名單常數:三個備份目錄、四個備份檔樣式、新套直譯器 C:\\Python314 都在常數裡;
     把任一個備份目錄(或它的上層 / 下層)放進刪除清單 → 規劃結果一定是「只報不刪」
  G  安裝未全綠(主鏈 exit 3 / 七項不同 / 健康頁不是 200)→ 拒絕清除,一個都不刪
  H  正常:舊目錄(含自帶 python)+ 舊排程 + 舊安裝包資料夾 + 舊環境變數 → 先存三地並四項驗證、印清單、刪、複查;
     舊的全不見、備份目錄一個不少、白名單雜湊不變;清單外、長得很像的目錄不動
  B  舊目錄裡有備份檔 → 整項只報不刪;不確定是不是本系統(沒有 flask_backend\\serve.py)→ 只報不刪
  K  三地有一地放不進去 → 備份四項不過 → 停手不刪
  R  複查偽造一項不符(演練 seam)→ 報「清除失敗:哪一項」並從備份包還原(目錄雜湊、排程、環境變數都回來)
  python test_cleanup_old.py              驗現行
  python test_cleanup_old.py --redproof   9-5 三條紅向:① 白名單清空 → W 翻紅 ② 拿掉閘 → G 翻紅 ③ 拿掉還原 → R 翻紅
"""
import http.server
import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = tempfile.mkdtemp(prefix='cleanup_t_')
SITES = {k: os.path.join(BASE, 'bk', k) for k in ('local', 'hub', 'acer')}
os.environ.update(ATLAS_BK_LOCAL=SITES['local'], ATLAS_BK_HUB=SITES['hub'], ATLAS_BK_ACER=SITES['acer'], ATLAS_DRILL='1')
sys.path.insert(0, os.path.join(ROOT, 'deploy_129'))
import _cleanup_old as C   # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF      # noqa: E402  紅向框架(第十六項第 1 件)
# 紅向框架:REDFRAME_SKIP_REAL=1 → 跳過會碰真 Windows 排程器 / 使用者層環境變數的 cleanup_real
#   (R 情境 2026-10-17 起走 OsSandbox,不碰真系統;H 情境只在非 --redproof 模式跑,仍是真排程)
SKIP_REAL = os.environ.get('REDFRAME_SKIP_REAL') == '1'

RES = []
TASK = 'atlas_clean_test_old_server'
ENVN = 'ATLAS_CLEAN_TEST_OLDVAR'


def ck(n, ok, d='', got=None):
    RES.append((n, bool(ok), got))   # got = 被測產品行為的實際值(紅向框架行為層用)
    print('  [%s] %s%s' % ('OK' if ok else 'NG', n, '' if ok else '   ← ' + str(d)[:500]))


def health_server():
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

        def log_message(self, *a):
            pass
    s = socketserver.TCPServer(('127.0.0.1', 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, s.server_address[1]


def mk_old(base, name='SmartPN'):
    old = os.path.join(base, name)
    os.makedirs(os.path.join(old, 'app', 'flask_backend'))
    open(os.path.join(old, 'app', 'flask_backend', 'serve.py'), 'w').write('# old\n')
    os.makedirs(os.path.join(old, 'python'))
    open(os.path.join(old, 'python', 'python.exe'), 'wb').write(b'MZ fake')
    return old


def mk_target(base):
    t = os.path.join(base, 'atlas-core')
    os.makedirs(os.path.join(t, 'flask_backend', 'data'))
    open(os.path.join(t, 'flask_backend', 'serve.py'), 'w').write('# new\n')
    return t


def cleanup_real():
    if SKIP_REAL:
        return
    subprocess.run(['schtasks', '/Delete', '/TN', TASK, '/F'], capture_output=True)
    try:
        C.write_env('使用者層', ENVN, None, 1)
    except Exception:                                                # noqa: BLE001
        pass


def scen_w(mod, tag=''):
    print('\n── W 白名單常數與刪除清單擋下 ──')
    ck('W1 常數含三個備份目錄', all(x in mod.WL_BACKUP_DIRS for x in (r'D:\atlas_backup', r'D:\smartpn-secrets\backup\129', r'D:\atlas_backup_129')), mod.WL_BACKUP_DIRS)
    ck('W2 常數含備份檔樣式 換庫前備份_*.db / 進場前庫備份_*.db / atlas_129_*.zip',
       all(x in mod.WL_BACKUP_FILE_PATTERNS for x in ('換庫前備份_*.db', '進場前庫備份_*.db', 'atlas_129_*.zip')), mod.WL_BACKUP_FILE_PATTERNS)
    ck('W3 常數含 live ME129 ie5 AppData Python314（主）與 C:\\Python314（次）',
       r'C:\Users\ie5\AppData\Local\Programs\Python\Python314' in mod.WL_INTERPRETERS
       and r'C:\Python314' in mod.WL_INTERPRETERS,
       mod.WL_INTERPRETERS)
    base = os.path.join(BASE, 'w' + tag)
    tgt = mk_target(base)
    here = os.path.join(base, 'oneclick')
    os.makedirs(here)
    # 把三地備份目錄(演練位置)做成「長得像舊安裝」並放進刪除清單:必須只報不刪
    victims = []
    for k, d in SITES.items():
        os.makedirs(os.path.join(d, 'app', 'flask_backend'), exist_ok=True)
        open(os.path.join(d, 'app', 'flask_backend', 'serve.py'), 'w').write('#')
        victims.append({'path': d, 'install_root': os.path.join(d, 'app')})
    victims.append({'path': os.path.join(BASE, 'bk'), 'install_root': os.path.join(SITES['local'], 'app')})      # 上層也不行
    cfg = {'cleanup': {'old_dirs': victims + [{'path': here, 'install_root': here}, {'path': tgt, 'install_root': tgt}]}}
    p = mod.plan(cfg, tgt, here, tasks_xml=lambda n: None, env={}, procs=[])
    dels = [it['path'] for it in p['delete']]
    ck('W4 備份目錄(含上層)、一鍵安裝資料夾、本次安裝目標放進刪除清單 → 全部只報不刪', not dels, dels,
       got=[os.path.relpath(x, BASE) for x in dels])
    ck('W5 網路路徑一律擋', bool(mod.forbidden(r'\\172.16.1.222\ME_Storage\x', mod.whitelist(tgt, here))))
    # W6/W7(v2r5 劇本 S2 實得):本次安裝目標正在服務 → 看門狗狀態檔 / 連線位址檔被改寫不算白名單變動;程式檔被改仍要抓到
    fb = os.path.join(tgt, 'flask_backend')
    os.makedirs(fb, exist_ok=True)
    open(os.path.join(fb, 'watchdog_status.json'), 'w').write('{"at": "1"}')
    open(os.path.join(tgt, '連線位址.txt'), 'w', encoding='utf-8').write('http://a:5000')
    open(os.path.join(fb, 'serve.py'), 'w').write('# v1\n')
    h0 = mod.fingerprint(tgt, 'stable')
    open(os.path.join(fb, 'watchdog_status.json'), 'w').write('{"at": "2"}')
    open(os.path.join(tgt, '連線位址.txt'), 'w', encoding='utf-8').write('http://b:5000')
    ck('W6 服務執行中改寫 watchdog_status.json / 連線位址.txt → 本次安裝目標 stable 指紋不變', mod.fingerprint(tgt, 'stable') == h0)
    open(os.path.join(fb, 'serve.py'), 'w').write('# v2\n')
    ck('W7 程式檔 serve.py 被改 → stable 指紋要變(放寬只限逐名的狀態檔)', mod.fingerprint(tgt, 'stable') != h0)
    for d in SITES.values():
        shutil.rmtree(os.path.join(d, 'app'), ignore_errors=True)
    return [RES[-5][1], RES[-4][1], RES[-3][1], RES[-2][1], RES[-1][1]]


def scen_g(mod, port, tag=''):
    print('\n── G 安裝未全綠就不清 ──')
    base = os.path.join(BASE, 'g' + tag)
    tgt = mk_target(base)
    old = mk_old(base)
    cfg = {'cleanup': {'old_dirs': [{'path': old, 'install_root': os.path.join(old, 'app')}]}}
    out = []
    for name, gate, prt in (('主鏈 exit 3', {'chain_rc': 3, 'seven_ok': True}, port), ('七項不同', {'chain_rc': 0, 'seven_ok': False}, port),
                            ('健康頁不是 200(沒人聽)', {'chain_rc': 0, 'seven_ok': True}, 1)):
        r = mod.run(gate, cfg, tgt, None, prt, log=lambda m: None)
        ok = r['status'] == 'refused' and os.path.isdir(old)
        ck('G %s → 拒絕清除、舊目錄仍在' % name, ok, (r['status'], r['reason']), got=(r['status'], os.path.isdir(old)))
        out.append(ok)
    return out


def scen_h(port):
    print('\n── H 正常清除 ──')
    base = os.path.join(BASE, 'h')
    tgt = mk_target(base)
    here = os.path.join(base, 'oneclick')
    os.makedirs(here)
    open(os.path.join(here, '進場前庫備份_20261015_1300.db'), 'wb').write(b'bk')
    old = mk_old(base)
    look = mk_old(base, 'SmartPN_like')                              # 清單外、長得很像:不動
    pk = os.path.join(base, 'Desktop', 'SmartPN_Install_129')
    os.makedirs(os.path.join(pk, '安裝包_old'))
    open(os.path.join(pk, '安裝包_old', 'MANIFEST.json'), 'w').write('{}')
    for d in SITES.values():
        os.makedirs(d, exist_ok=True)
    open(os.path.join(SITES['local'], 'atlas_129_old.zip'), 'wb').write(b'old backup')
    subprocess.run(['schtasks', '/Create', '/TN', TASK, '/TR', '"%s" "%s"' % (os.path.join(old, 'python', 'python.exe'), os.path.join(old, 'app', 'flask_backend', 'boot.py')),
                    '/SC', 'ONCE', '/ST', '23:59', '/F'], capture_output=True)
    C.write_env('使用者層', ENVN, os.path.join(old, 'app', 'spec.xlsx'), 1)
    ck('H0 前提:舊排程與舊環境變數真的建出來', C.task_xml(TASK) is not None and ('使用者層', ENVN) in C.read_env())
    cfg = {'cleanup': {'old_dirs': [{'path': old, 'install_root': os.path.join(old, 'app')}], 'old_tasks': [TASK, 'atlas_no_such_task'],
                       'old_pack_dirs': [pk], 'old_env_names': [ENVN]}}
    wl_fp = {d: C.fingerprint(d) for d in list(SITES.values()) + [here, look]}
    lines = []
    r = C.run({'chain_rc': 0, 'seven_ok': True}, cfg, tgt, here, port, log=lines.append, ts='T_H')
    txt = '\n'.join(lines)
    ck('H1 完成(status=done)、刪 4 項(目錄 2、排程 1、環境變數 1)', r['status'] == 'done' and len(r['deleted']) == 4, (r['status'], r['reason'], txt[-800:]))
    ck('H2 第 2 步四項都過且有印', all(('備份驗證%s' % n) in txt and '[OK]' in [l for l in lines if ('備份驗證%s' % n) in l][0] for n in '①②③④'), txt[:600])
    ck('H3 第 3 步印出將要刪除的清單(路徑 / 排程名、大小、為什麼)', '將要刪除的清單(4 項)' in txt and old in txt and TASK in txt and 'bytes' in txt and '舊安裝' in txt)
    ck('H4 舊的全不見:舊目錄、舊安裝包資料夾、舊排程、舊環境變數', not os.path.exists(old) and not os.path.exists(pk) and C.task_xml(TASK) is None
       and ('使用者層', ENVN) not in C.read_env())
    zips = [os.path.join(d, C.BACKUP_NAME % 'T_H') for d in SITES.values()]
    ck('H5 備份一個不少:三地各一份清除前備份、舊備份檔還在、白名單(備份目錄 / 一鍵安裝資料夾 / 清單外的像目錄)雜湊不變',
       all(os.path.isfile(z) for z in zips) and os.path.isfile(os.path.join(SITES['local'], 'atlas_129_old.zip'))
       and all(C.fingerprint(d) == h for d, h in wl_fp.items() if d not in SITES.values()) and os.path.isdir(look),
       [d for d, h in wl_fp.items() if C.fingerprint(d) != h])
    ck('H6 第 5 步複查有逐項印(刪的已不存在、白名單仍在且雜湊不變)', txt.count('已不存在:[OK]') == 4 and '仍在且雜湊不變:[OK]' in txt)
    ck('H7 清單上不存在的排程只報不刪(不報錯)', 'atlas_no_such_task —— 不存在' in txt)
    return zips


def scen_b(port):
    print('\n── B 有備份檔 / 不確定 → 只報不刪 ──')
    base = os.path.join(BASE, 'b')
    tgt = mk_target(base)
    old = mk_old(base)
    open(os.path.join(old, 'app', '換庫前備份_20261015.db'), 'wb').write(b'x')
    unk = os.path.join(base, 'NotOurs')
    os.makedirs(unk)
    cfg = {'cleanup': {'old_dirs': [{'path': old, 'install_root': os.path.join(old, 'app')}, {'path': unk, 'install_root': unk}]}}
    p = C.plan(cfg, tgt, None, tasks_xml=lambda n: None, env={}, procs=[])
    ck('B1 舊目錄裡有備份檔 → 只報不刪(理由寫明不得刪除任何備份)', not p['delete'] and any('備份檔' in it['why'] for it in p['report']), p)
    ck('B2 不確定是不是本系統 → 只報不刪', any('不確定' in it['why'] and it['path'] == unk for it in p['report']), p['report'])
    busy = mk_old(os.path.join(base, 'busy'))
    p2 = C.plan({'cleanup': {'old_dirs': [{'path': busy, 'install_root': os.path.join(busy, 'app')}]}}, tgt, None, tasks_xml=lambda n: None, env={},
                procs=[(4321, os.path.join(busy, 'python', 'python.exe'), 'x')])
    ck('B3 有行程正在用舊目錄 → 只報不刪', not p2['delete'] and '4321' in p2['report'][0]['why'], p2)
    r = C.run({'chain_rc': 0, 'seven_ok': True}, cfg, tgt, None, port, log=lambda m: None)
    ck('B4 run:沒有可刪的 → status=nothing,兩個目錄都還在', r['status'] == 'nothing' and os.path.isdir(old) and os.path.isdir(unk), r)


def scen_k(port):
    print('\n── K 備份四項不過 → 停手不刪 ──')
    base = os.path.join(BASE, 'k')
    tgt = mk_target(base)
    old = mk_old(base)
    saved = os.environ['ATLAS_BK_ACER']
    bad = os.path.join(BASE, 'k_acer_is_a_file')
    open(bad, 'w').write('x')
    C.bk.SITE_ACER = os.path.join(bad, 'sub')                        # 第三地放不進去
    try:
        r = C.run({'chain_rc': 0, 'seven_ok': True}, {'cleanup': {'old_dirs': [{'path': old, 'install_root': os.path.join(old, 'app')}]}},
                  tgt, None, port, log=lambda m: None, ts='T_K')
    finally:
        C.bk.SITE_ACER = saved
    ck('K1 一地放不進去 → status=backup_failed、舊目錄仍在', r['status'] == 'backup_failed' and os.path.isdir(old), r)


class OsSandbox:
    """R 情境的作業系統層沙箱(紅向修理 2026-10-17):把 _cleanup_old 的 schtasks(_run)、登錄檔環境變數
    (read_env / write_env)、行程表(list_processes)換成行程內的假貨 —— 產品的 run / plan / build_backup /
    delete_item / gone / restore 全部照真的跑,只是它們碰到的「排程器」與「使用者層環境變數」是記憶體裡的 dict。
    ★不建真排程、不寫 HKCU;不認得的外部指令一律丟例外(fail-loud,不得安靜放行到真系統)。"""
    NAMES = ('_run', 'read_env', 'write_env', 'list_processes')

    def __init__(self, mod):
        self.mod, self.tasks, self.env, self.calls = mod, {}, {}, []
        self.orig = {n: getattr(mod, n) for n in self.NAMES}

    def _run(self, cmd, timeout=120):
        self.calls.append(list(cmd))
        if not cmd or str(cmd[0]).lower() != 'schtasks':
            raise RuntimeError('沙箱:不認得的外部指令(不放行到真系統):%r' % (cmd,))
        op = str(cmd[1]).lower()
        name = cmd[cmd.index('/TN') + 1]
        if op == '/query':
            return (0, self.tasks[name]) if name in self.tasks else (1, 'ERROR: 沙箱裡沒有排程 %s' % name)
        if op == '/delete':
            return (0, 'SUCCESS') if self.tasks.pop(name, None) is not None else (1, 'ERROR: 沙箱裡沒有排程 %s' % name)
        if op == '/create':
            if '/XML' in cmd:
                raw = open(cmd[cmd.index('/XML') + 1], 'rb').read()
                xml = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8')
            else:
                tr = cmd[cmd.index('/TR') + 1]
                xml = '<?xml version="1.0" encoding="UTF-16"?><Task><Actions><Exec><Command>%s</Command></Exec></Actions></Task>' % tr
            self.tasks[name] = xml
            return 0, 'SUCCESS'
        raise RuntimeError('沙箱:不認得的 schtasks 動作 %r' % (cmd,))

    def read_env(self):
        return dict(self.env)

    def write_env(self, scope, name, value, typ):
        if value is None:
            if (scope, name) not in self.env:
                return False, '沙箱:%s %s 本來就不存在' % (scope, name)
            del self.env[(scope, name)]
        else:
            self.env[(scope, name)] = (value, typ)
        return True, ''

    def __enter__(self):
        for n in self.NAMES:
            setattr(self.mod, n, (lambda: []) if n == 'list_processes' else getattr(self, n))
        bad = [n for n in self.NAMES if getattr(self.mod, n) is self.orig[n]]
        if bad:
            raise RF.RedInvalid('沙箱沒裝上:%s 仍是真的' % bad)
        return self

    def __exit__(self, *a):
        for n, f in self.orig.items():
            setattr(self.mod, n, f)


def scen_r(mod, port):
    with OsSandbox(mod) as sb:
        return _scen_r(mod, port, sb)


def _scen_r(mod, port, sb):
    print('\n── R 複查偽造一項不符 → 清除失敗並還原(作業系統層沙箱:不建真排程、不寫 HKCU)──')
    base = os.path.join(BASE, 'r' + str(len(RES)))
    tgt = mk_target(base)
    old = mk_old(base)
    mod._run(['schtasks', '/Create', '/TN', TASK, '/TR', '"%s" x' % os.path.join(old, 'python', 'python.exe'), '/SC', 'ONCE', '/ST', '23:59', '/F'])
    mod.write_env('使用者層', ENVN, os.path.join(old, 'python'), 1)
    ck('R0 前提:沙箱裡排程與環境變數真的建起來了(否則 R2 的「回來」是空測)',
       mod.task_xml(TASK) is not None and ('使用者層', ENVN) in mod.read_env(), (sorted(sb.tasks), sorted(sb.env)))
    fp0 = mod.fingerprint(old)
    os.environ['ATLAS_CLEAN_SIM_RECHECK'] = old
    lines = []
    try:
        r = mod.run({'chain_rc': 0, 'seven_ok': True}, {'cleanup': {'old_dirs': [{'path': old, 'install_root': os.path.join(old, 'app')}],
                                                                    'old_tasks': [TASK], 'old_env_names': [ENVN]}},
                    tgt, None, port, log=lines.append, ts='T_R')
    finally:
        os.environ.pop('ATLAS_CLEAN_SIM_RECHECK', None)
    ok1 = r['status'] == 'failed_restored' and ('清除失敗:%s 仍在' % old) in r['reason']
    ck('R1 報「清除失敗:<哪一項>」(status=failed_restored)', ok1, (r['status'], r['reason'], '\n'.join(lines)[-600:]),
       got=r['status'])
    deleted = any(len(c) > 1 and str(c[1]).lower() == '/delete' for c in sb.calls)   # 沙箱收到的指令第 2 個字是刪除
    got2 = (mod.fingerprint(old) == fp0, mod.task_xml(TASK) is not None, ('使用者層', ENVN) in mod.read_env(), deleted)
    ok2 = got2[0] and got2[1] and got2[2]
    ck('R2 從備份包還原:舊目錄逐檔雜湊與刪前相同、排程回來、環境變數回來', ok2, got2, got=got2[:3])
    ck('R3 前提:清除那一步真的刪過排程(否則「排程回來」是沒刪過)', deleted, sb.calls)
    return [ok1, ok2]


def main():
    srv, port = health_server()
    try:
        cleanup_real()
        if '--redproof' in sys.argv:
            import importlib
            red = []
            verdicts = []

            def rows(i):
                return [(n, ok, g) for n, ok, g in RES[i:]]

            def swap(m, attr, new):
                o = getattr(m, attr)
                setattr(m, attr, new)
                return None if getattr(m, attr) is not o else 'C.%s 沒被換掉' % attr

            def judge(name, target, base_obs, red_rows, mech):
                v = RF.judge(name, target, base_obs, red_rows, mech)
                verdicts.append(v)
                print('  ' + v.line())
                return v
            # 正向基準(沒破壞)
            i0 = len(RES)
            scen_w(importlib.reload(C), '_pos')
            i1 = len(RES)
            scen_g(importlib.reload(C), port, '_pos')
            base_obs = RF.observations(rows(i0))
            W4 = [n for n, _o, _g in RES[i0:i1] if n.startswith('W4')]
            G = [n for n, _o, _g in RES[i1:] if n.startswith('G ')]
            m1 = importlib.reload(C)
            m1.WL_BACKUP_DIRS = ()
            mech1 = swap(m1, 'whitelist', lambda target, here: [])   # ① 白名單清空
            j = len(RES)
            r1 = scen_w(m1)
            v1 = judge('① 白名單清空', W4[0], base_obs, rows(j), mech1)
            red.append(('① 白名單清空 → W4 翻紅', not [o for n_, o, _g in RES[j:] if n_.startswith('W4')][0] and v1.counted))   # 原寫 r1[3] 指到 W6(索引錯),改按名字取 W4
            m2 = importlib.reload(C)
            mech2 = swap(m2, 'gate_check', lambda gate, port: (True, []))   # ② 拿掉閘
            j = len(RES)
            r2 = scen_g(m2, port)
            v2 = judge('② 拿掉閘', tuple(G), base_obs, rows(j), mech2)
            red.append(('② 拿掉閘 → G 全翻紅', not any(r2) and v2.counted))
            # ③ 拿掉還原:R 情境改走作業系統層沙箱(OsSandbox),不再碰真排程 / HKCU → 不必再跳過
            i2 = len(RES)
            scen_r(importlib.reload(C), port)                           # 正向基準(沒破壞)
            base_r = RF.observations(rows(i2))
            R2 = [n for n, _o, _g in RES[i2:] if n.startswith('R2')]
            m3 = importlib.reload(C)
            mech3 = swap(m3, 'restore', lambda zp, items, log: (True, []))   # ③ 拿掉還原(假裝還原成功)
            j = len(RES)
            r3 = scen_r(m3, port)
            v3 = judge('③ 拿掉還原', R2[0], base_r, rows(j), mech3)
            red.append(('③ 拿掉還原 → R2 翻紅', not r3[1] and v3.counted))
            print()
            for n, ok in red:
                print('  紅向 %s:%s' % (n, '紅(正確)' if ok else '綠(不合:測試沒咬到或框架判非有效)'))
            print('紅向框架:' + RF.summary(verdicts))
            return 0 if all(ok for _, ok in red) else 1
        scen_w(C)
        scen_g(C, port)
        scen_h(port)
        scen_b(port)
        scen_k(port)
        scen_r(C, port)
    finally:
        cleanup_real()
        srv.shutdown()
        shutil.rmtree(BASE, ignore_errors=True)
    n = sum(1 for _, ok, _g in RES if ok)
    print('\n%d/%d' % (n, len(RES)))
    return 0 if n == len(RES) else 1


if __name__ == '__main__':
    sys.exit(main())

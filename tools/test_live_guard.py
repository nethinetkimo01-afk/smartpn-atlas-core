# -*- coding: utf-8 -*-
"""回歸測試不得跑在活的 5140 上:拒跑機制自證(工單 20261012_上線前修正與129安裝 第二項)。
  1 is_live 真值表(任何主機的 5140 埠 / 庫路徑 = station.db 為活;其他埠、其他庫不是)
  2 紅向:把每支『會寫入』的腳本指向「活站」→ 一律 exit 3、沒碰 5140(5140 庫前後逐表列數相同)
  3 紅向:設了 LIVE_READONLY_ACCEPTANCE=1 也不放行『會寫入』的腳本;只放行 writes=False 的純瀏覽驗收
  4 控制組:不給 --base ⇒ 自動起隔離複本(庫不是 station.db、健康頁 200),結束後關掉、5140 庫仍不變
  5 掃描:tools\\ 下凡預設 --base 指 5140 的腳本,都已接上守門(不得再有裸的 default 5140)

紅向框架(第十六項第 1 件;D 隊修理 2026-10-17):
  第 2/2b/2c/3 段原本把腳本直接指向活的 5140,守門一旦失效就會寫進真站 → 上一輪一律「未跑」。
  改成沙箱:每支腳本在一個包裝子行程裡跑,包裝先把 _live_guard 的 LIVE_PORT 換成沙箱埠 5876
  (RF.replace_once,錨點要恰好命中),腳本原始碼裡寫死的 http://127.0.0.1:5140 改指 5876、
  寫到資料中心的路徑改指暫存;5876 沒有任何人在聽(跑前確認),守門失效時腳本也只會撞到一個死埠。
  另外包裝層硬擋:socket 連 5140/5000/5040/5797/172.16.x/me129、sqlite 以可寫方式開 smartpn-station 下的庫
  (uri + ?mode=ro 的唯讀開放行、記 SANDBOX_RO;例 verify_post_switch.py:48 在守門前唯讀挑 Model)、
  subprocess.run/call/check_* —— 碰到就印 SANDBOX_BLOCK 並丟例外(正向那一輪必須 0 次)。
  正向 = 守門原樣 → 腳本必須 exit 3 + 印「拒跑」;
  紅向 = 在 _live_guard 原始碼上 RF.replace_once 拿掉那道保護(2:整個 is_live 判斷;2b/2c:writes=False
  要環境變數那道;3:「環境變數不放行寫入」那道)→ 被測斷言(exit 3)必須翻紅,交 RF.judge 判。
全程不用 pipe 判 exit code。  python tools\\test_live_guard.py"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import _live_guard as G  # noqa: E402
import redframe as RF     # noqa: E402  紅向框架(第十六項第 1 件)

RES = []
VERDICTS = []
FAKE_PORT = '5876'        # D 隊埠範圍 5860-5879:沙箱「活站」埠(沒人在聽)
ISO_PORT = 5877           # 第 4 段隔離複本固定用這個埠(原本 OS 隨機給,會跑出隊伍埠範圍)
FAKE = 'http://127.0.0.1:' + FAKE_PORT


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def listening(port):
    out = subprocess.run(['netstat', '-ano'], capture_output=True, encoding='utf-8', errors='replace').stdout
    return any(('LISTENING' in ln and (':%s ' % port) in ln) for ln in out.splitlines())


def counts():
    c = sqlite3.connect('file:' + G.LIVE_DB.replace('\\', '/') + '?mode=ro', uri=True)
    out = {t: c.execute('select count(*) from "%s"' % t).fetchone()[0] for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall()}
    c.close()
    return out


class _R:
    def __init__(self, rc, out, err):
        self.returncode, self.stdout, self.stderr = rc, out, err


def run(args, env=None, timeout=120):
    e = dict(os.environ, PYTHONIOENCODING='utf-8')
    e.update(env or {})
    try:
        return subprocess.run([sys.executable] + args, cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace', env=e, timeout=timeout)
    except subprocess.TimeoutExpired as ex:
        return _R(None, (ex.stdout or '') if isinstance(ex.stdout, str) else '', 'TIMEOUT')


# ───────── 沙箱包裝(寫到暫存檔,子行程跑;只給本測試用) ─────────
WRAPPER = r'''# -*- coding: utf-8 -*-
import os, sys, types, socket, sqlite3, subprocess
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE, ROOT, SANDBOX, FAKE_PORT, MODE, SCRIPT = sys.argv[1:7]
ARGS = sys.argv[7:]
sys.path.insert(0, HERE)
import redframe as RF
FORBID_PORTS = {5140, 5000, 5040, 5797}


def _block(what):
    print('SANDBOX_BLOCK ' + what)
    sys.stdout.flush()


def _chk(addr):
    if isinstance(addr, tuple) and len(addr) >= 2:
        host, port = str(addr[0]), int(addr[1])
        if port in FORBID_PORTS or host.startswith('172.16.') or 'me129' in host.lower():
            _block('socket %s:%s' % (host, port))
            raise ConnectionRefusedError('sandbox: blocked %s:%s' % (host, port))


_oc, _ocx, _ocreate = socket.socket.connect, socket.socket.connect_ex, socket.create_connection
socket.socket.connect = lambda self, addr: (_chk(addr), _oc(self, addr))[1]
socket.socket.connect_ex = lambda self, addr: (_chk(addr), _ocx(self, addr))[1]
socket.create_connection = lambda addr, *a, **k: (_chk(addr), _ocreate(addr, *a, **k))[1]
_osq = sqlite3.connect


def _sq(db, *a, **k):
    if 'smartpn-station' in str(db).replace('\\', '/').lower():
        if k.get('uri') and str(db).endswith('?mode=ro'):     # 唯讀開(不寫入、不留資料;本測試的 counts() 也這樣讀)→ 放行但記一筆
            print('SANDBOX_RO sqlite %s' % db)
            return _osq(db, *a, **k)
        _block('sqlite %s' % db)
        raise sqlite3.OperationalError('sandbox: blocked live db %s' % db)
    return _osq(db, *a, **k)


sqlite3.connect = _sq


def _nosub(*a, **k):
    _block('subprocess %s' % (a[:1],))
    raise RuntimeError('sandbox: subprocess blocked')


subprocess.run = subprocess.call = subprocess.check_call = subprocess.check_output = _nosub
os.system = _nosub

GP = os.path.join(HERE, '_live_guard.py')
src = open(GP, encoding='utf-8').read()
GUARD_ALL = "    if not is_live(base, db):\n        return\n"
GUARD_ENV = "    if writes or os.environ.get('LIVE_READONLY_ACCEPTANCE') != '1':\n"
try:
    src = RF.replace_once(src, 'LIVE_PORT = 5140\n', 'LIVE_PORT = %s\n' % FAKE_PORT)      # 沙箱 seam(不是破壞)
    if MODE == 'noguard':          # 紅向 2:拿掉整個「目標是活站」判斷
        src = RF.replace_once(src, GUARD_ALL, '    return\n')
    elif MODE == 'noenvcheck':     # 紅向 2b/2c:純瀏覽不再要求 LIVE_READONLY_ACCEPTANCE=1
        src = RF.replace_once(src, GUARD_ENV, '    if writes:\n')
    elif MODE == 'envwrites':      # 紅向 3:環境變數連寫入型也放行
        src = RF.replace_once(src, GUARD_ENV, "    if os.environ.get('LIVE_READONLY_ACCEPTANCE') != '1':\n")
    elif MODE != 'intact':
        raise RF.RedInvalid('未知 mode ' + MODE)
except RF.RedInvalid as ex:
    print('RedInvalid:' + str(ex))
    sys.exit(97)
mod = types.ModuleType('_live_guard')
mod.__file__ = GP
exec(compile(src, GP, 'exec'), mod.__dict__)
sys.modules['_live_guard'] = mod
print('SANDBOX_READY LIVE_PORT=%s MODE=%s' % (mod.LIVE_PORT, MODE))
sys.stdout.flush()

SP = os.path.join(ROOT, SCRIPT)
s = open(SP, encoding='utf-8').read()
for live in ('http://127.0.0.1:5140', 'http://localhost:5140'):
    s = s.replace(live, 'http://127.0.0.1:' + FAKE_PORT)
dc = SANDBOX.replace('\\', '/') + '/dc'
s = s.replace('D:\\\\smartpn-datacenter', dc).replace('D:\\smartpn-datacenter', dc)
sys.argv = [SP] + ARGS
os.chdir(ROOT)
g = {'__name__': '__main__', '__file__': SP, '__builtins__': __builtins__}
exec(compile(s, SP, 'exec'), g)
'''

SANDBOX = tempfile.mkdtemp(prefix='lg_sbx_')
WRAP = os.path.join(SANDBOX, '_lg_wrap.py')
with open(WRAP, 'w', encoding='utf-8') as f:
    f.write(WRAPPER)


def sbx(mode, script_args, env=None):
    r = run([WRAP, HERE, ROOT, SANDBOX, FAKE_PORT, mode] + script_args, env)
    out = r.stdout or ''
    obs = {'rc': r.returncode, '拒跑': '拒跑' in out, 'sandbox_block': out.count('SANDBOX_BLOCK')}
    return r, obs, ('RedInvalid' in out and r.returncode == 97)


def red_case(fid, nm, script_args, break_mode, env=None):
    """正向(守門原樣)→ 必須 exit 3 + 拒跑、沙箱 0 次攔截;紅向(拿掉那道保護)→ 交框架判。"""
    rp, op, _ = sbx('intact', script_args, env)
    ok_p = rp.returncode == 3 and op['拒跑'] and op['sandbox_block'] == 0 and 'SANDBOX_READY LIVE_PORT=' + FAKE_PORT in (rp.stdout or '')
    ck(nm, ok_p, (rp.returncode, (rp.stdout or '')[-200:], (rp.stderr or '')[-200:]))
    base = RF.observations([(fid, ok_p, op)])
    rr, orr, mech = sbx(break_mode, script_args, env)
    ok_r = rr.returncode == 3 and orr['拒跑']
    v = RF.judge('%s【紅向:%s】' % (nm, break_mode), fid, base, [(fid, ok_r, orr)],
                 mech_error=((rr.stdout or '').strip().splitlines()[-1] if mech else None))
    VERDICTS.append(v)
    print('  ' + v.line() + '  (紅向那一輪:rc=%s 沙箱攔截 %d 次)' % (rr.returncode, orr['sandbox_block']))
    sys.stdout.flush()


# 1 真值表
ck('1 is_live:本機/任何主機的 5140 埠 = 活', G.is_live('http://127.0.0.1:5140') and G.is_live('http://localhost:5140/x') and G.is_live('http://172.16.5.110:5140'))
ck('1b is_live:別的埠 / 別的庫 = 不是活', not G.is_live('http://127.0.0.1:5791') and not G.is_live(None, r'C:\x\y.db') and G.is_live(None, G.LIVE_DB))

# 沙箱前提:沙箱埠沒人在聽(否則守門失效時可能打到別人的服務)
ck('0 沙箱前提:%s 沒有任何人在聽' % FAKE_PORT, not listening(FAKE_PORT))
if listening(FAKE_PORT):
    print('沙箱埠被占用,停手(不跑第 2/3 段)')
    sys.exit(1)

before = counts()
T = os.environ['TEMP']
# 2 紅向:會寫入的腳本指向「活站」(沙箱埠)→ 拒跑
CASES = [
    ('align_check', ['tools/align_check.py', '--base', FAKE]),
    ('align_values_diff', ['tools/align_values_diff.py', '--base', FAKE]),
    ('layout_check', ['tools/layout_check.py', '--base', FAKE]),
    ('import_first_gate', ['tools/import_first_gate.py', '--out', os.path.join(SANDBOX, '_lg_out'), '--base', FAKE]),
    ('verify_vi_headers', ['tools/verify_vi_headers.py', '--base', FAKE, '--out', os.path.join(SANDBOX, '_lg_out2')]),
    ('verify_post_switch', ['tools/verify_post_switch.py', '--base', FAKE]),
    ('real_5140_update', ['tools/real_5140_update.py', '--out', os.path.join(SANDBOX, '_lg_out3'), '--base', FAKE]),
    ('edit_page_selfcheck', ['tools/edit_page_selfcheck.py', '--base', FAKE]),
    ('sim_data', ['tools/sim_data.py']),
]
for name, args in CASES:
    red_case('2:' + name, '2 %s 指向活站 → 拒跑(exit 3)' % name, args, 'noguard')
# 純瀏覽的真機驗收腳本:沒設環境變數 → 拒跑
red_case('2b', '2b summary_tab_shots_5140(純瀏覽)沒設 LIVE_READONLY_ACCEPTANCE → 拒跑', ['tools/summary_tab_shots_5140.py'], 'noenvcheck')
red_case('2c', '2c screen_columns_check --which worktree(純瀏覽)沒設環境變數 → 拒跑',
         ['tools/screen_columns_check.py', '--which', 'worktree', '--out', os.path.join(SANDBOX, '_lg_out4')], 'noenvcheck')
# 3 環境變數不放行寫入型
red_case('3', '3 設了 LIVE_READONLY_ACCEPTANCE=1,寫入型(real_5140_update)仍拒跑',
         ['tools/real_5140_update.py', '--out', os.path.join(SANDBOX, '_lg_out3'), '--base', FAKE], 'envwrites', {'LIVE_READONLY_ACCEPTANCE': '1'})
# 3b/3c:只在行程內呼叫 guard()(純函式,不連線)
code = ('import sys; sys.path.insert(0, r"%s"); import _live_guard as G; G.guard("http://127.0.0.1:5140", writes=False); print("PASSED")' % HERE)
r = run(['-c', code], {'LIVE_READONLY_ACCEPTANCE': '1'})
ck('3b 設了環境變數,純瀏覽(writes=False)才放行', r.returncode == 0 and 'PASSED' in r.stdout, (r.returncode, r.stdout[-200:]))
base3 = RF.observations([('3c', r.returncode == 0, (r.returncode, r.stdout.strip().splitlines()[-1:] if r.stdout.strip() else []))])
r = run(['-c', code])
# 壞輸入式:同一支 guard(writes=False),好輸入 = 有設環境變數(3b,放行)、壞輸入 = 沒設(3c);觀測值 = guard 子行程的 exit code + 最後一行
v = RF.judge('3c 紅向:沒設 LIVE_READONLY_ACCEPTANCE 的純瀏覽', '3c', base3,
             [('3c', r.returncode == 0, (r.returncode, r.stdout.strip().splitlines()[-1:] if r.stdout.strip() else []))])
VERDICTS.append(v); print('  ' + v.line())
ck('3c 沒設環境變數,純瀏覽也拒跑', r.returncode == 3, (r.returncode, r.stdout[-200:]))
after = counts()
ck('2d 全程 5140 庫逐表列數前後相同(沒碰活的庫)', before == after, {k: (before[k], after.get(k)) for k in before if before[k] != after.get(k)})
ck('2e 沙箱埠 %s 跑完仍沒人在聽' % FAKE_PORT, not listening(FAKE_PORT))

# 4 控制組:隔離複本(埠固定 5877,隊伍埠範圍內)
ck('4pre 隔離複本埠 %d 沒人在聽' % ISO_PORT, not listening(ISO_PORT))
code2 = ('import sys, json, urllib.request; sys.path.insert(0, r"%s"); import _live_guard as G; G._free_port = lambda: %d; b = G.resolve_base(None); '
         'h = json.load(urllib.request.urlopen(b + "/api/health", timeout=10)); print("BASE", b); print("DBFILE", h.get("db_file"))' % (HERE, ISO_PORT))
r = run(['-c', code2])
m = re.search(r'BASE (http://127\.0\.0\.1:(\d+))', r.stdout or '')
db = re.search(r'DBFILE (\S+)', r.stdout or '')
ck('4 控制組:不給 --base → 隔離複本(臨時埠、非 5140、庫不是 station.db)', r.returncode == 0 and m and m.group(2) != '5140' and db and db.group(1) != 'station.db', (r.returncode, (r.stdout or '')[-300:], (r.stderr or '')[-200:]))
ck('4b 隔離複本用完已關(該埠沒人在聽)', bool(m) and not listening(m.group(2)))
ck('4c 控制組之後 5140 庫仍逐表列數相同', counts() == before)

# 5 掃描:沒有裸的 default 5140
bare = []
for fn in sorted(os.listdir(HERE)):
    if fn.endswith('.py') and fn not in ('_live_guard.py', 'test_live_guard.py'):
        txt = open(os.path.join(HERE, fn), encoding='utf-8', errors='replace').read()
        if re.search(r"add_argument\('--base',\s*default='http://127\.0\.0\.1:5140'", txt) and not re.search(r'guard\(|resolve_base\(', txt):
            bare.append(fn)
ck('5 沒有任何腳本的 --base 預設是裸的 5140(有預設 5140 的都已接守門)', not bare, bare)
shutil.rmtree(SANDBOX, ignore_errors=True)
print('=' * 50)
print('拒跑活的 5140:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(0 if all(RES) else 1)

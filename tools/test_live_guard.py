# -*- coding: utf-8 -*-
"""回歸測試不得跑在活的 5140 上:拒跑機制自證(工單 20261012_上線前修正與129安裝 第二項)。
  1 is_live 真值表(任何主機的 5140 埠 / 庫路徑 = station.db 為活;其他埠、其他庫不是)
  2 紅向:把每支『會寫入』的腳本指向活的 5140 → 一律 exit 3、沒碰 5140(5140 庫前後逐表列數相同)
  3 紅向:設了 LIVE_READONLY_ACCEPTANCE=1 也不放行『會寫入』的腳本;只放行 writes=False 的純瀏覽驗收
  4 控制組:不給 --base ⇒ 自動起隔離複本(庫不是 station.db、健康頁 200),結束後關掉、5140 庫仍不變
  5 掃描:tools\\ 下凡預設 --base 指 5140 的腳本,都已接上守門(不得再有裸的 default 5140)
全程不用 pipe 判 exit code。  python tools\\test_live_guard.py"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import _live_guard as G  # noqa: E402
import redframe as RF     # noqa: E402  紅向框架(第十六項第 1 件)

RES = []
VERDICTS = []
# 第一輪紅向框架:REDFRAME_SKIP_LIVE=1 時,凡會把腳本指向活的 5140 的紅向(2/2b/2c/3)不跑、記「未跑」(規則:看得出可能寫 5140 → 不跑)
SKIP_LIVE = os.environ.get('REDFRAME_SKIP_LIVE') == '1'
NOT_RUN = []


def red_noref(name, ok, got):
    # 第 2 段的紅向沒有「好輸入」的正向那一輪(同一支腳本指向非活的目標)可比 → 框架判無效(基準取不到)
    v = RF.judge(name, name, {}, [(name, ok, got)])
    VERDICTS.append(v); print('  ' + v.line())


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def counts():
    c = sqlite3.connect('file:' + G.LIVE_DB.replace('\\', '/') + '?mode=ro', uri=True)
    out = {t: c.execute('select count(*) from "%s"' % t).fetchone()[0] for (t,) in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall()}
    c.close()
    return out


def run(args, env=None):
    e = dict(os.environ, PYTHONIOENCODING='utf-8')
    e.update(env or {})
    return subprocess.run([sys.executable] + args, cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace', env=e, timeout=120)


# 1 真值表
ck('1 is_live:本機/任何主機的 5140 埠 = 活', G.is_live('http://127.0.0.1:5140') and G.is_live('http://localhost:5140/x') and G.is_live('http://172.16.5.110:5140'))
ck('1b is_live:別的埠 / 別的庫 = 不是活', not G.is_live('http://127.0.0.1:5791') and not G.is_live(None, r'C:\x\y.db') and G.is_live(None, G.LIVE_DB))

before = counts()
# 2 紅向:會寫入的腳本指向活的 5140 → 拒跑
LIVE = 'http://127.0.0.1:5140'
CASES = [
    ('align_check', ['tools/align_check.py', '--base', LIVE]),
    ('align_values_diff', ['tools/align_values_diff.py', '--base', LIVE]),
    ('layout_check', ['tools/layout_check.py', '--base', LIVE]),
    ('import_first_gate', ['tools/import_first_gate.py', '--out', os.path.join(os.environ['TEMP'], '_lg_out'), '--base', LIVE]),
    ('verify_vi_headers', ['tools/verify_vi_headers.py', '--base', LIVE, '--out', os.path.join(os.environ['TEMP'], '_lg_out2')]),
    ('verify_post_switch', ['tools/verify_post_switch.py', '--base', LIVE]),
    ('real_5140_update', ['tools/real_5140_update.py', '--out', os.path.join(os.environ['TEMP'], '_lg_out3'), '--base', LIVE]),
    ('edit_page_selfcheck', ['tools/edit_page_selfcheck.py', '--base', LIVE]),
    ('sim_data', ['tools/sim_data.py']),
]
for name, args in CASES:
    nm = '2 紅向:%s 指向活的 5140 → 拒跑(exit 3)' % name
    if SKIP_LIVE:
        NOT_RUN.append(nm); print('  [未跑] ' + nm + '(可能寫 5140)'); continue
    r = run(args)
    ok = r.returncode == 3 and '拒跑' in r.stdout
    red_noref(nm, ok, (r.returncode, r.stdout[-120:]))
    ck(nm, ok, (r.returncode, r.stdout[-200:], r.stderr[-200:]))
# 純瀏覽的真機驗收腳本:沒設環境變數 → 拒跑
for nm, args in (('2b 紅向:summary_tab_shots_5140(純瀏覽)沒設 LIVE_READONLY_ACCEPTANCE → 拒跑', ['tools/summary_tab_shots_5140.py']),
                 ('2c 紅向:screen_columns_check --which worktree(純瀏覽)沒設環境變數 → 拒跑', ['tools/screen_columns_check.py', '--which', 'worktree', '--out', os.path.join(os.environ['TEMP'], '_lg_out4')])):
    if SKIP_LIVE:
        NOT_RUN.append(nm); print('  [未跑] ' + nm + '(可能碰 5140)'); continue
    r = run(args)
    red_noref(nm, r.returncode == 3, (r.returncode, r.stdout[-120:]))
    ck(nm, r.returncode == 3, (r.returncode, r.stdout[-200:]))
# 3 環境變數不放行寫入型
nm = '3 設了 LIVE_READONLY_ACCEPTANCE=1,寫入型(real_5140_update)仍拒跑'
if SKIP_LIVE:
    NOT_RUN.append(nm); print('  [未跑] ' + nm + '(可能寫 5140)')
else:
    r = run(['tools/real_5140_update.py', '--out', os.path.join(os.environ['TEMP'], '_lg_out3'), '--base', LIVE], {'LIVE_READONLY_ACCEPTANCE': '1'})
    red_noref(nm, r.returncode == 3, (r.returncode, r.stdout[-120:]))
    ck(nm, r.returncode == 3, (r.returncode, r.stdout[-200:]))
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

# 4 控制組:隔離複本
code2 = ('import sys, json, urllib.request; sys.path.insert(0, r"%s"); import _live_guard as G; b = G.resolve_base(None); '
         'h = json.load(urllib.request.urlopen(b + "/api/health", timeout=10)); print("BASE", b); print("DBFILE", h.get("db_file"))' % HERE)
r = run(['-c', code2])
m = re.search(r'BASE (http://127\.0\.0\.1:(\d+))', r.stdout)
db = re.search(r'DBFILE (\S+)', r.stdout)
ck('4 控制組:不給 --base → 隔離複本(臨時埠、非 5140、庫不是 station.db)', r.returncode == 0 and m and m.group(2) != '5140' and db and db.group(1) != 'station.db', (r.returncode, r.stdout[-300:], r.stderr[-200:]))
ck('4b 隔離複本用完已關(該埠沒人在聽)', bool(m) and not any(('LISTENING' in ln and (':%s ' % m.group(2)) in ln) for ln in subprocess.run(['netstat', '-ano'], capture_output=True, encoding='utf-8', errors='replace').stdout.splitlines()))
ck('4c 控制組之後 5140 庫仍逐表列數相同', counts() == before)

# 5 掃描:沒有裸的 default 5140
bare = []
for fn in sorted(os.listdir(HERE)):
    if fn.endswith('.py') and fn not in ('_live_guard.py', 'test_live_guard.py'):
        txt = open(os.path.join(HERE, fn), encoding='utf-8', errors='replace').read()
        if re.search(r"add_argument\('--base',\s*default='http://127\.0\.0\.1:5140'", txt) and not re.search(r'guard\(|resolve_base\(', txt):
            bare.append(fn)
ck('5 沒有任何腳本的 --base 預設是裸的 5140(有預設 5140 的都已接守門)', not bare, bare)
print('=' * 50)
print('拒跑活的 5140:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary(VERDICTS) + (';未跑 %d(可能碰 5140)' % len(NOT_RUN) if NOT_RUN else ''))
sys.exit(0 if all(RES) else 1)

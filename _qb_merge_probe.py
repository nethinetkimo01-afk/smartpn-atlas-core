# -*- coding: utf-8 -*-
r"""Q-B 實查：「合併實際人數」功能現況（**只查不改**）。

Jim 令：禁重造已存在功能。本檔只做**取樣與定位**，不寫任何檔、不動任何資料。
"""
import ast
import io
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
APP = os.path.join(FB, 'app.py')
DBF = os.path.join(FB, 'database.py')


def head(t):
    print('\n' + '=' * 92)
    print(t)
    print('=' * 92)


def grep(path, pat, limit=40, width=140):
    rx = re.compile(pat)
    L = io.open(path, encoding='utf-8', errors='replace').read().split('\n')
    n = 0
    for i, l in enumerate(L, 1):
        if rx.search(l):
            print('%5d: %s' % (i, l.strip()[:width]))
            n += 1
            if n >= limit:
                print('   …（截斷）')
                break
    if not n:
        print('   （0 命中）')


head('① 前端：合併 UI 在哪個檔、哪個元件')
for f in ('ie_cell_detail.html', 'ie_interface.html', 'ie_list.html', 'bianche.html'):
    p = os.path.join(ROOT, f)
    if not os.path.exists(p):
        print('%-24s 不存在' % f); continue
    s = io.open(p, encoding='utf-8', errors='replace').read()
    print('%-24s 合併字樣 %3d 處 | openMergeModal %d | unmergeGroup %d | rowspan %d'
          % (f, len(re.findall(r'合併|合并', s)), s.count('openMergeModal'),
             s.count('unmergeGroup'), s.count('rowspan')))

head('② 前端呼叫的 group / merge API（機械抽字串）')
s = io.open(os.path.join(ROOT, 'ie_cell_detail.html'), encoding='utf-8', errors='replace').read()
urls = set(re.findall(r'["\'`](/api/[A-Za-z0-9_/${}.\-]+)["\'`]', s))
for u in sorted(urls):
    if any(k in u for k in ('group', 'merge', 'actual')):
        print('   ', u)

head('③ 後端：route 含 group/merge')
src = io.open(APP, encoding='utf-8').read()
for n in ast.walk(ast.parse(src)):
    if (isinstance(n, ast.Call) and getattr(n.func, 'attr', None) == 'route'
            and n.args and isinstance(n.args[0], ast.Constant)
            and isinstance(n.args[0].value, str)):
        v = n.args[0].value
        if 'group' in v or 'merge' in v:
            print('   app.py:%-5d %s' % (n.lineno, v))

head('④ 後端：database.py 裡的 group 函式')
grep(DBF, r'^def .*group|^def .*merge', limit=30)

head('⑤ 哪個 route 送出哪一個頁面（決定合併掛在舊 ART 層還是新 Model 層）')
grep(APP, r"send_from_directory\('\.\.', 'ie_|@app\.route\('/ie", limit=30)

head('⑥ 真庫：合併狀態存在哪個表、哪個欄（掃 schema 定義）')
grep(DBF, r'ie_actual_group|actual_group|CREATE TABLE.*group|group_id', limit=40)

head('⑦ 隔離複本實查 schema（不碰正式庫；用 129 fixture 唯讀開）')
fix = os.environ.get('ATLAS_FIXTURE_DB',
                     r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
if os.path.exists(fix):
    c = sqlite3.connect('file:%s?mode=ro' % fix.replace('\\', '/'), uri=True)
    tabs = [r[0] for r in c.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    print('   129 fixture 表數 %d' % len(tabs))
    for t in tabs:
        if 'group' in t.lower() or 'merge' in t.lower():
            cols = [r[1] for r in c.execute('PRAGMA table_info(%s)' % t)]
            cnt = c.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0]
            print('   ★表 %-26s 筆數=%-6d 欄=%s' % (t, cnt, cols))
    # 任何表裡帶 group_id 的欄
    print('   -- 帶 group_id 欄的表 --')
    for t in tabs:
        cols = [r[1] for r in c.execute('PRAGMA table_info(%s)' % t)]
        g = [x for x in cols if 'group' in x.lower()]
        if g:
            cnt = c.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0]
            print('     %-28s 筆數=%-6d group 欄=%s' % (t, cnt, g))
else:
    print('   fixture 不存在：%s' % fix)

head('⑧ 編製表取數走哪一支（第 4 題：取合併後還是合併前）')
grep(DBF, r'def zone_theory|def build_result|actual_operators', limit=40)

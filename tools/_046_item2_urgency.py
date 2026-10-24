# -*- coding: utf-8 -*-
r"""往來 046 第二項:「查 · 已實作退回」急欄填 2(中樞裁定照抄),並 append 急欄改動帳一行。
只改那一格;改前改後逐列比對,除那一列外一個字都不得變。"""
import io
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\00_任務順序.md'
LOG = r'D:\smartpn-datacenter\DC\3_過程\急欄改動帳.md'
OLD = '|  | **查 · 已實作退回** |'
NEW = '| 2 | **查 · 已實作退回** |'

raw = io.open(P, encoding='utf-8', newline='').read()
n = raw.count(OLD)
if n != 1:
    print('[X] 改前那一格出現 %d 次(要 1 次),不改' % n)
    sys.exit(2)
new = raw.replace(OLD, NEW)
a, b = raw.splitlines(True), new.splitlines(True)
diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
if len(a) != len(b) or len(diff) != 1:
    print('[X] 改動列數不是 1:', len(a), len(b), diff)
    sys.exit(2)
io.open(P, 'w', encoding='utf-8', newline='').write(new)
print('改了第 %d 列:' % (diff[0] + 1))
print('  改前', a[diff[0]][:60].rstrip())
print('  改後', b[diff[0]][:60].rstrip())

t = io.open(LOG, encoding='utf-8').read()
row = ('| %s | 查 · 已實作退回 | 空白 → 2 | 046 第二項乾跑表(046第二項) | '
       'Jim 2026-10-12「資料是否完整為我第 2 優先,**第一優先,是資料正確性,就是防呆**」 |\n'
       % time.strftime('%Y-%m-%d %H:%M'))
if not t.endswith('\n'):
    row = '\n' + row
io.open(LOG, 'a', encoding='utf-8').write(row)
print('急欄改動帳 append:', row.strip())

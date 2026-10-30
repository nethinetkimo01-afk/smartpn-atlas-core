# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(往來 072 第一項 各批;Drive id 本輪已用 Drive 查詢按檔名查到)。

用法:python tools\\_ckpt_add_072.py <批號> <Drive id> <Drive 上的大小 b> <子項說明>
Drive 欄只寫 id(待中樞裁第 116 筆:preflight 第 12 項要整格只有 id),大小比對寫進子項欄。
"""
import io
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
b, fid, dsize, item = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
d = r'D:\smartpn-datacenter\DC\5_產出\072_往來'
hit = [f for f in os.listdir(d) if f.startswith('072第一項_第%02d批_' % b)]
assert len(hit) == 1, hit
local = os.path.getsize(os.path.join(d, hit[0]))
assert str(local) == dsize, 'Drive 大小 %s ≠ 本機 %s' % (dsize, local)
assert re.fullmatch(r'[A-Za-z0-9_-]{10,}', fid), fid
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = item + '(Drive 按檔名查,大小 %s b 與本機相同)' % dsize
row = '| %d | %s | %s | `5_產出/072_往來/%s` | `%s` |' % (n, time.strftime('%Y-%m-%d %H:%M'), item, hit[0], fid)
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
back = io.open(P, encoding='utf-8').read()
assert back == t + ('' if t.endswith('\n') else '\n') + row + '\n', '回讀不同'
print(row)

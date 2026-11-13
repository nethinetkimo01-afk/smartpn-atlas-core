# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(往來 092;Drive id 本輪已用 Drive 查詢按檔名查到;大小對本機才寫)。

用法:python tools\\_ckpt_add_092.py <項> <本機相對路徑(DC 底下,/ 分隔)> <Drive id> <Drive 大小 b> <描述>
"""
import io
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
P = os.path.join(DC, r'3_過程\檢查點帳.md')
item, rel, did, dsz, desc = sys.argv[1:6]
local = os.path.getsize(os.path.join(DC, rel.replace('/', '\\')))
if int(dsz) != local:
    print('Drive 大小 %s b != 本機 %d b,不寫' % (dsz, local))
    sys.exit(1)
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
row = '| %d | %s | 往來 092 %s:%s(Drive 按檔名查,大小 %s b 與本機相同) | `%s` | `%s` |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item, desc, dsz, rel, did)
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
back = io.open(P, encoding='utf-8').read()
print(row)
print('回讀含本列 =', row in back)

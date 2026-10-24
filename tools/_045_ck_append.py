# -*- coding: utf-8 -*-
r"""往來 045:檢查點帳 append 一筆(只加不改)。用法:python tools\_045_ck_append.py "<子項>" "<結果檔相對 DC>" <Drive 檔 id>"""
import io
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
name, rel, fid = sys.argv[1], sys.argv[2], sys.argv[3]
if not os.path.isfile(os.path.join(r'D:\smartpn-datacenter\DC', rel.replace('/', os.sep))):
    print('[X] 結果檔不存在', rel)
    sys.exit(2)
t = io.open(P, encoding='utf-8').read()
nums = [int(m) for m in re.findall(r'^\| (\d+) \|', t, re.M)]
n = max(nums) + 1
row = '| %d | %s | %s | `%s` | %s |\n' % (n, time.strftime('%Y-%m-%d %H:%M'), name, rel, fid)
if not t.endswith('\n'):
    row = '\n' + row
io.open(P, 'a', encoding='utf-8').write(row)
print('第 %d 筆' % n, row.strip())

# -*- coding: utf-8 -*-
"""3_過程\\檢查點帳.md append 一列(號碼 = 最後一列 + 1)。用法:python tools\\_054_ckpt.py <子項> <結果檔相對路徑> <Drive 欄>"""
import io, re, sys, time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
F = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
item, path, drive = sys.argv[1:4]
raw = io.open(F, encoding='utf-8', newline='').read()
nums = [int(m) for m in re.findall(r'(?m)^\| (\d+) \|', raw)]
n = max(nums) + 1
row = '| %d | %s | %s | `%s` | %s |' % (n, time.strftime('%Y-%m-%d %H:%M'), item, path, drive)
sep = '' if raw.endswith('\n') else '\n'
io.open(F, 'a', encoding='utf-8', newline='').write(sep + row + '\n')
print('檢查點帳第 %d 列已寫' % n)

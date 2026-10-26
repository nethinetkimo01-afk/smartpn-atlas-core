# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(號碼接最後一列 +1)。Drive 欄寫沒查(往來 052 第 81 筆:本機兩件齊先記,同步後補 id)。
用法:python tools\\_ckpt_add.py "<子項>" "<結果檔相對路徑,用 />" """
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
item, path = sys.argv[1], sys.argv[2]
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
row = '| %d | %s | %s | `%s` | Drive 沒查 · 本輪沒有 Drive 查詢工具、G: 掛載看不到 DC(往來 052 第 81 筆:本機兩件齊先記,同步後補 id) |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item, path)
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)

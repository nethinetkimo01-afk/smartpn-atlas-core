# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(查 · 狀態待查 第 12 批;Drive id 本輪已用 Drive 查詢按檔名查到)。

用法:python tools\\_ckpt_add_b12.py <Drive 上的大小 b>
"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('佇列 查 · 狀態待查 第 12 批(第 166~180 條 / 共 225):已實作 7 / 未實作 7 / 規格缺 1 / 已移除 0;15 條紅向線沒量過 ⇒ 量表三段'
        '(pure 查檔 + 5140 唯讀複本 / repo 沙盒小 repo 量 leak gate 三層,經 heavy 類 1 rc 0 / ui 沙盒站 verify_vi_headers.py 原樣 + 只改兩個路徑的複本 + 真瀏覽器補量,經 heavy 類 4 rc 0;'
        '沙盒樹沿用第 9 批 tree_4e71533;5140 真庫 sha 各段前後相同)、判定工具量表自檢紅向 16/16;產品碼 dcecdf8;工具 commit 93549a4 沒 push;還剩 3 批')
row = '| %d | %s | %s | `5_產出/031_往來/查狀態待查/第12批_結果_20261027.md` | `1bVNocxOcVJw7Cc4WSRMb9XTstk_Kj_Qn`(按檔名查,大小 %s b、修改時間 = 本機) |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item, sys.argv[1])
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)

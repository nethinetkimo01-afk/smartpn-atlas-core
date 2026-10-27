# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(查 · 狀態待查 第 11 批;Drive id 本輪已用 Drive 查詢按檔名查到)。

用法:python tools\\_ckpt_add_b11.py <Drive 上的大小 b>
"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('佇列 查 · 狀態待查 第 11 批(第 151~165 條 / 共 225):已實作 1 / 未實作 14 / 規格缺 0 / 已移除 0;15 條紅向線沒量過 ⇒ 量表三段'
        '(pure 查檔 + 5140 唯讀複本,內含第 21 批 base 段原樣重跑 / ui 沙盒真瀏覽器量對齊、頁簽、右上角 / ui2 窄視窗補量頁簽橫捲,兩段經 heavy 類 4 rc 0;'
        '沙盒樹沿用第 9 批 tree_4e71533;5140 真庫 sha 各段前後相同)、判定工具量表自檢紅向 15/15;產品碼 dcecdf8;工具 commit 3ce072e 沒 push;還剩 4 批')
row = '| %d | %s | %s | `5_產出/031_往來/查狀態待查/第11批_結果_20261027.md` | `1x4IfgcmMG2DmUC5skZ9UI882YLyuXr_C`(按檔名查,大小 %s b、修改時間 = 本機) |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item, sys.argv[1])
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)

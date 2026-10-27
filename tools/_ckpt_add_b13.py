# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(查 · 狀態待查 第 13 批;Drive id 本輪已用 Drive 查詢按檔名查到)。

用法:python tools\\_ckpt_add_b13.py <Drive 上的大小 b>
"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('佇列 查 · 狀態待查 第 13 批(第 181~195 條 / 共 225):已實作 9 / 未實作 5 / 規格缺 1 / 已移除 0;15 條紅向線沒量過 ⇒ pure 量表'
        '(raw 重算 + 5140 唯讀複本 + 對平表 / 匯入報告 / 匯入程式;5140 真庫 sha 前後相同)+ 既有驗收腳本 test_unique_guard 42/42、test_assign_precondition 29/29、'
        'verify_list_rows 6/6 原樣跑(經 heavy 類 4 rc 0)、判定工具量表自檢紅向 18/18;產品碼 dcecdf8;工具 commit bb9046a 沒 push;還剩 2 批')
row = '| %d | %s | %s | `5_產出/031_往來/查狀態待查/第13批_結果_20261027.md` | `13xdF9Sj2B5EP2vvzK9zedzefB-xyHusg`(按檔名查,大小 %s b、修改時間 = 本機) |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item, sys.argv[1])
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)

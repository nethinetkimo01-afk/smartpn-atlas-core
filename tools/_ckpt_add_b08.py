# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(查 · 狀態待查 第 8 批;Drive id 本輪已用 Drive 查詢按檔名查到)。"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('佇列 查 · 狀態待查 第 8 批(第 106~120 條 / 共 225):已實作 4 / 未實作 8 / 規格缺 3 / 已移除 0;15 條紅向線沒量過 ⇒ 自寫量表'
        '(pure / api 沙盒站 / 瀏覽器段經 heavy 類 4 rc 0,C-1262、C-1299 驗收工具沙盒原樣重跑、ui2 補量前提;51-3~51-5 用 acc_024_lock 16 段 25/25;5140 真庫 sha 前後相同)、'
        '判定工具量表自檢紅向 11/11;產品碼 dcecdf8;工具 commit 495d102 沒 push;還剩 7 批')
row = '| %d | %s | %s | `5_產出/031_往來/查狀態待查/第08批_結果_20261027.md` | `1PvBmg9pMI988J4_sgckss5smQcs_23bq`(按檔名查,大小 15446 b、修改時間 = 本機) |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item)
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)

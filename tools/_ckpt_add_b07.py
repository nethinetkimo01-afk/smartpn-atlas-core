# -*- coding: utf-8 -*-
"""檢查點帳 append 一列(查 · 狀態待查 第 7 批;Drive id 本輪已用 Drive 查詢按檔名查到)。"""
import io
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\smartpn-datacenter\DC\3_過程\檢查點帳.md'
t = io.open(P, encoding='utf-8').read()
n = max(int(m.group(1)) for m in re.finditer(r'(?m)^\| (\d+) \|', t)) + 1
item = ('佇列 查 · 狀態待查 第 7 批(第 91~105 條 / 共 225):已實作 6 / 未實作 5 / 規格缺 4 / 已移除 0;15 條紅向線沒量過 ⇒ 自寫量表'
        '(api 沙盒站;瀏覽器段經 heavy 類 4 rc 0,含 C-1112 四分區量測原樣重跑;44-4-d 的 C-1007 驗收工具在沙盒複本重跑;5140 真庫 sha 前後相同)、'
        '判定工具量表自檢紅向 7/7;產品碼 dcecdf8;工具 commit 3913064 沒 push;還剩 8 批')
row = '| %d | %s | %s | `5_產出/031_往來/查狀態待查/第07批_結果_20261027.md` | `1tTHkU7KfoynaCRHb5gHK7R0Bzm72z6OJ`(按檔名查,大小 13053 b、修改時間 = 本機) |' % (
    n, time.strftime('%Y-%m-%d %H:%M'), item)
io.open(P, 'a', encoding='utf-8', newline='').write(('' if t.endswith('\n') else '\n') + row + '\n')
print(row)
